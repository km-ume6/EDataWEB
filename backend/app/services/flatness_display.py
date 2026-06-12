"""平坦度の集計・表示（検査帳票向け。tropeel_transfer の抽出ルールを LOT 単位に適用）。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .tropeel_db import FlatnessRow, fetch_by_slip_prefix, flatness_lot_prefix, is_configured


@dataclass(frozen=True)
class MetricRule:
    key: str
    label: str
    spec_text: str
    unit: str
    aggregate: str  # max | min | max_abs
    limit: float | None
    cmp: str  # lt | le | ge | abs_le
    db_field: str | None  # Flatness_Measurements 列


# 検査シートの平坦度項目（PLTV ← LTV5_PWI）
METRIC_RULES: tuple[MetricRule, ...] = (
    MetricRule("ttv", "TTV", "< 5.0", "μm", "max", 5.0, "lt", "ttv"),
    MetricRule("ltv", "LTV", "< 0.4", "μm", "max", 0.4, "lt", "ltv5"),
    MetricRule("pltv", "PLTV", "100.0", "%", "min", 100.0, "ge", "ltv5_pwi"),
    MetricRule("bow", "Bow", "± 30", "μm", "max_abs", 30.0, "abs_le", "bow"),
    MetricRule("warp", "WARP", "< 50", "μm", "max", 50.0, "lt", "warp"),
)

EPC044_EXTRA_RULES: tuple[MetricRule, ...] = (
    MetricRule("warp", "WARP", "< 60", "μm", "max", 60.0, "lt", "warp"),
    MetricRule("tir", "TIR", "< 5", "μm", "max", 5.0, "lt", "tir"),
    MetricRule("ltir", "LTIR", "< 0.4", "μm", "max", 0.4, "lt", "ltir"),
)


def metric_rules_for(format_code: str | None) -> tuple[MetricRule, ...]:
    if format_code == "EPC044-01":
        return METRIC_RULES[:4] + EPC044_EXTRA_RULES
    return METRIC_RULES


def _field_value(row: FlatnessRow, field: str | None) -> float | None:
    if not field:
        return None
    return getattr(row, field, None)


def _aggregate(values: list[float], mode: str) -> float | None:
    if not values:
        return None
    if mode == "max":
        return max(values)
    if mode == "min":
        return min(values)
    if mode == "max_abs":
        return max(abs(v) for v in values)
    return None


def _judge(value: float | None, rule: MetricRule) -> str | None:
    if value is None or rule.limit is None:
        return None
    if rule.cmp == "lt":
        return "OK" if value < rule.limit else "NG"
    if rule.cmp == "le":
        return "OK" if value <= rule.limit else "NG"
    if rule.cmp == "ge":
        return "OK" if value >= rule.limit else "NG"
    if rule.cmp == "abs_le":
        return "OK" if abs(value) <= rule.limit else "NG"
    return None


def _fmt_date(value: Any) -> str | None:
    if value is None:
        return None
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d")
    s = str(value).strip()
    return s[:10] if len(s) >= 10 else s or None


def _latest_measured_at(rows: list[FlatnessRow]) -> str | None:
    dates = [r.measured_at for r in rows if r.measured_at is not None]
    if not dates:
        return None
    return _fmt_date(max(dates))


def _scope_rows_for_spots(
    all_rows: list[FlatnessRow], process_slip_no: str
) -> list[FlatnessRow]:
    """③〜⑤用: 伝票No一致LOTを優先。6桁のみのときは -1 等を試す。"""
    slip = (process_slip_no or "").strip()
    if not slip or not all_rows:
        return []

    exact = [r for r in all_rows if r.lot_no == slip]
    if exact:
        return exact

    if len(slip) >= 6 and slip[:6] == slip:
        for candidate in (f"{slip}-1", slip):
            lot_rows = [r for r in all_rows if r.lot_no == candidate]
            if lot_rows:
                return lot_rows

    best = max(
        all_rows,
        key=lambda r: (r.ltv5 is not None, r.ltv5 if r.ltv5 is not None else -1e9),
    )
    return [r for r in all_rows if r.lot_no == best.lot_no]


def _pick_spot_rows(
    rows: list[FlatnessRow],
) -> tuple[FlatnessRow | None, FlatnessRow | None, FlatnessRow | None]:
    """③〜⑤ = 測定ID古い順 1〜3件目。"""
    if not rows:
        return None, None, None
    oldest = sorted(rows, key=lambda x: x.id)
    return (
        oldest[0],
        oldest[1] if len(oldest) > 1 else None,
        oldest[2] if len(oldest) > 2 else None,
    )


def _build_report_grid(
    rows: list[FlatnessRow], *, process_slip_no: str, format_code: str | None = None
) -> list[dict[str, Any]]:
    """帳票用: ①=MAX, ②=MIN, ③〜⑤=古い順1〜3, Max列=LOT代表値。"""
    rules = metric_rules_for(format_code)
    spot_pool = _scope_rows_for_spots(rows, process_slip_no)
    spot_a, spot_b, spot_c = _pick_spot_rows(spot_pool)
    spot_labels = (
        ["古い順1", "古い順2", "古い順3"]
        if spot_pool
        else ["", "", ""]
    )

    grid: list[dict[str, Any]] = []
    for rule in rules:
        item: dict[str, Any] = {
            "label": rule.label,
            "spec": rule.spec_text,
            "unit": rule.unit,
            "col_max": None,
            "col_min": None,
            "col_3": None,
            "col_4": None,
            "col_5": None,
            "col_3_label": spot_labels[0],
            "col_4_label": spot_labels[1],
            "col_5_label": spot_labels[2],
            "lot_value": None,
            "pass_fail": None,
            "note": None,
        }
        if not rule.db_field:
            grid.append(item)
            continue
        vals = [
            v
            for r in rows
            if (v := _field_value(r, rule.db_field)) is not None
        ]
        if vals:
            item["col_max"] = max(vals)
            item["col_min"] = min(vals)
            item["lot_value"] = _aggregate(vals, rule.aggregate)
            item["pass_fail"] = _judge(item["lot_value"], rule)
        for spot_row, key in (
            (spot_a, "col_3"),
            (spot_b, "col_4"),
            (spot_c, "col_5"),
        ):
            if spot_row is not None:
                item[key] = _field_value(spot_row, rule.db_field)
        grid.append(item)
    return grid


def _row_dict(r: FlatnessRow) -> dict[str, Any]:
    return {
        "id": r.id,
        "lot_no": r.lot_no,
        "no": r.no,
        "ttv": r.ttv,
        "ltv5": r.ltv5,
        "ltv5_pwi": r.ltv5_pwi,
        "bow": r.bow,
        "warp": r.warp,
        "tir": r.tir,
        "ltir": r.ltir,
    }


def build_flatness_view(
    *,
    lot_no: str,
    process_slip_no: str | None,
    format_code: str | None = None,
) -> dict[str, Any]:
    slip = (process_slip_no or "").strip()
    prefix = flatness_lot_prefix(slip)
    base: dict[str, Any] = {
        "lot_no": lot_no,
        "process_slip_no": process_slip_no,
        "flatness_lookup_key": prefix or None,
        "flatness_lookup_prefix": prefix or None,
    }

    if not slip:
        return {
            **base,
            "configured": True,
            "connected": False,
            "message": "伝票Noが未入力のため平坦度DBを検索できません（LOT番号は伝票No先頭6文字で照合）",
            "summary": [],
            "report_grid": [],
            "measured_at": None,
            "highlights": [{"kind": "（データなし）", "row": None}],
            "rows": [],
            "row_count": 0,
        }

    if not is_configured():
        return {
            **base,
            "configured": False,
            "message": "平坦度DB未設定（tropeel_transfer/.env の TROPEEL_DB_*）",
            "summary": [],
            "report_grid": [],
            "measured_at": None,
            "highlights": [],
            "rows": [],
            "row_count": 0,
        }

    try:
        rows = fetch_by_slip_prefix(slip)
    except Exception as e:
        return {
            **base,
            "configured": True,
            "connected": False,
            "message": str(e),
            "summary": [],
            "report_grid": [],
            "measured_at": None,
            "highlights": [],
            "rows": [],
            "row_count": 0,
        }

    rules = metric_rules_for(format_code)
    summary = []
    for rule in rules:
        if not rule.db_field:
            summary.append(
                {
                    "key": rule.key,
                    "label": rule.label,
                    "spec": rule.spec_text,
                    "unit": rule.unit,
                    "rule": rule.aggregate.upper(),
                    "value": None,
                    "pass_fail": None,
                    "note": "平坦度DBに未登録（他シート参照・後日DB化）",
                }
            )
            continue
        vals = [
            v
            for r in rows
            if (v := _field_value(r, rule.db_field)) is not None
        ]
        agg_val = _aggregate(vals, rule.aggregate)
        summary.append(
            {
                "key": rule.key,
                "label": rule.label,
                "spec": rule.spec_text,
                "unit": rule.unit,
                "rule": rule.aggregate.upper(),
                "value": agg_val,
                "pass_fail": _judge(agg_val, rule),
                "note": None,
            }
        )

    spot_pool = _scope_rows_for_spots(rows, slip)
    highlights: list[dict[str, Any]] = []
    if spot_pool:
        for i, r in enumerate(sorted(spot_pool, key=lambda x: x.id)[:4], 1):
            highlights.append({"kind": f"古い順 {i}", "row": _row_dict(r)})
    else:
        highlights.append({"kind": "（データなし）", "row": None})

    return {
        "configured": True,
        "connected": True,
        **base,
        "row_count": len(rows),
        "measured_at": _latest_measured_at(rows),
        "report_grid": _build_report_grid(rows, process_slip_no=slip, format_code=format_code),
        "spot_lot_no": spot_pool[0].lot_no if spot_pool else None,
        "summary": summary,
        "highlights": highlights,
        "rows": [_row_dict(r) for r in rows],
    }
