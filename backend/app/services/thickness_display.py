"""TV5（厚さμm）— 外注厚み粗さDB（VBA 転記と同じ SQL Server）。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .tropeel_db import connect, flatness_lot_prefix, is_configured

SPEC_CENTER = 535.0
SPEC_TOLERANCE = 20.0
SPEC_LABEL = "535 ± 20"
POS_LABELS = ("①", "②", "③", "④", "⑤")
COUNT_LABELS = ("№1", "№2", "№3", "№4", "№5")


@dataclass
class ThicknessCell:
    position: int
    count: int
    thickness_um: float


def _to_float(v) -> float | None:
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _lookup_keys(process_slip_no: str | None, lot_no: str | None) -> list[str]:
    keys: list[str] = []
    for raw in (process_slip_no, lot_no):
        s = (raw or "").strip()
        if s and s not in keys:
            keys.append(s)
        p6 = flatness_lot_prefix(s) if s else ""
        if p6 and p6 not in keys:
            keys.append(p6)
    return keys


def fetch_by_lot_no(lot_no: str) -> list[ThicknessCell]:
    key = (lot_no or "").strip()
    if not key:
        return []

    sql = (
        "SELECT 測定位置, 測定回数, 厚さμm "
        "FROM [外注厚み粗さDB] "
        "WHERE LTRIM(RTRIM(LOTNo)) = ? AND 厚さμm IS NOT NULL "
        "ORDER BY 測定回数 ASC, 測定位置 ASC"
    )
    sql_like = (
        "SELECT 測定位置, 測定回数, 厚さμm "
        "FROM [外注厚み粗さDB] "
        "WHERE LTRIM(RTRIM(LOTNo)) LIKE ? AND 厚さμm IS NOT NULL "
        "ORDER BY 測定回数 ASC, 測定位置 ASC"
    )

    out: list[ThicknessCell] = []
    with connect() as conn:
        cur = conn.cursor()
        for query, param in ((sql, (key,)), (sql_like, (f"%{key}%",))):
            if out:
                break
            for row in cur.execute(query, param).fetchall():
                pos = int(row[0]) if row[0] is not None else 0
                cnt = int(row[1]) if row[1] is not None else 0
                val = _to_float(row[2])
                if val is None or not (1 <= pos <= 5 and 1 <= cnt <= 5):
                    continue
                out.append(ThicknessCell(position=pos, count=cnt, thickness_um=val))
    return out


def _pass_fail(value: float | None) -> str | None:
    if value is None:
        return None
    lo, hi = SPEC_CENTER - SPEC_TOLERANCE, SPEC_CENTER + SPEC_TOLERANCE
    return "OK" if lo <= value <= hi else "NG"


def _build_grid(cells: list[ThicknessCell]) -> list[list[float | None]]:
    grid: list[list[float | None]] = [[None] * 5 for _ in range(5)]
    for c in cells:
        grid[c.count - 1][c.position - 1] = c.thickness_um
    return grid


def build_thickness_view(
    *,
    lot_no: str,
    process_slip_no: str | None,
) -> dict[str, Any]:
    lookup = None
    for key in _lookup_keys(process_slip_no, lot_no):
        lookup = key
        break

    base: dict[str, Any] = {
        "lot_no": lot_no,
        "process_slip_no": process_slip_no,
        "lookup_key": lookup,
        "lookup_column": "LOTNo",
        "spec": SPEC_LABEL,
        "unit": "μm",
    }

    if not _lookup_keys(process_slip_no, lot_no):
        return {
            **base,
            "configured": True,
            "connected": False,
            "message": "伝票No（または LOT №）が未入力のため厚みDBを検索できません",
            "grid": [],
            "rows": [],
            "overall_max": None,
            "overall_min": None,
            "pass_fail": None,
        }

    if not is_configured():
        return {
            **base,
            "configured": False,
            "message": "DB未設定（tropeel_transfer/.env の TROPEEL_DB_*）",
            "grid": [],
            "rows": [],
            "overall_max": None,
            "overall_min": None,
            "pass_fail": None,
        }

    records: list[ThicknessCell] = []
    used_key = None
    try:
        for key in _lookup_keys(process_slip_no, lot_no):
            records = fetch_by_lot_no(key)
            if records:
                used_key = key
                break
        if not records and _lookup_keys(process_slip_no, lot_no):
            used_key = _lookup_keys(process_slip_no, lot_no)[0]
    except Exception as e:
        return {
            **base,
            "configured": True,
            "connected": False,
            "message": str(e),
            "grid": [],
            "rows": [],
            "overall_max": None,
            "overall_min": None,
            "pass_fail": None,
        }

    base["lookup_key"] = used_key
    grid = _build_grid(records)
    all_vals = [v for row in grid for v in row if v is not None]
    overall_max = max(all_vals) if all_vals else None
    overall_min = min(all_vals) if all_vals else None

    rows_out: list[dict[str, Any]] = []
    for i, label in enumerate(COUNT_LABELS):
        row_vals = grid[i]
        present = [v for v in row_vals if v is not None]
        row_max = max(present) if present else None
        row_min = min(present) if present else None
        row_range = (row_max - row_min) if row_max is not None and row_min is not None else None
        rows_out.append(
            {
                "label": label,
                "count": i + 1,
                "positions": row_vals,
                "row_max": row_max,
                "row_range": row_range,
                "pass_fail": _pass_fail(row_max),
            }
        )

    msg = None
    if not records:
        msg = f"外注厚み粗さDBに LOTNo={used_key} のデータがありません"

    return {
        **base,
        "configured": True,
        "connected": True,
        "message": msg,
        "row_count": len(records),
        "grid": grid,
        "rows": rows_out,
        "position_labels": list(POS_LABELS),
        "overall_max": overall_max,
        "overall_min": overall_min,
        "overall_range": (overall_max - overall_min) if overall_max is not None and overall_min is not None else None,
        "pass_fail": _pass_fail(overall_max),
    }
