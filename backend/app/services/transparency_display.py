"""透過率DB（VBA FetchTransparencyData と同じ SQL Server / 透過率DB テーブル）。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .tropeel_db import connect, is_configured

SPEC_MIN = 35.0
SPEC_MAX = 55.0
SPEC_LABEL = "35.0〜55.0"


@dataclass
class TransparencyRow:
    instruction_no: str | None
    center: float | None
    of_value: float | None
    angle90: float | None
    measured_at: Any


def _to_float(v) -> float | None:
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def fetch_by_lot_number(lot_number: str) -> list[TransparencyRow]:
    """VBA: WHERE LotNumber = '...'"""
    key = (lot_number or "").strip()
    if not key:
        return []

    sql = (
        "SELECT 製造指示書No, Center, [OF], Angle90, 日付 "
        "FROM 透過率DB "
        "WHERE LTRIM(RTRIM(LotNumber)) = ? "
        "ORDER BY 日付 DESC"
    )
    sql_like = (
        "SELECT 製造指示書No, Center, [OF], Angle90, 日付 "
        "FROM 透過率DB "
        "WHERE LTRIM(RTRIM(LotNumber)) LIKE ? "
        "ORDER BY 日付 DESC"
    )

    rows: list[TransparencyRow] = []
    with connect() as conn:
        cur = conn.cursor()
        for query, param in ((sql, (key,)), (sql_like, (f"%{key}%",))):
            if rows:
                break
            for row in cur.execute(query, param).fetchall():
                rows.append(
                    TransparencyRow(
                        instruction_no=str(row[0]).strip() if row[0] is not None else None,
                        center=_to_float(row[1]),
                        of_value=_to_float(row[2]),
                        angle90=_to_float(row[3]),
                        measured_at=row[4],
                    )
                )
    return rows


def _pass_fail(value: float | None) -> str | None:
    if value is None:
        return None
    return "OK" if SPEC_MIN <= value <= SPEC_MAX else "NG"


def _summary_from_latest(latest: dict | None) -> list[dict[str, Any]]:
    if not latest:
        return []
    positions = (
        ("center", "中央 (Center)"),
        ("of", "OF"),
        ("angle90", "R (Angle90)"),
    )
    out: list[dict[str, Any]] = []
    for key, label in positions:
        val = latest.get(key)
        out.append(
            {
                "key": key,
                "label": label,
                "spec": SPEC_LABEL,
                "unit": "%",
                "value": val,
                "pass_fail": _pass_fail(val),
            }
        )
    return out


def build_transparency_view(
    *,
    lot_no: str,
    process_slip_no: str | None,
) -> dict[str, Any]:
    lookup = (process_slip_no or "").strip() or (lot_no or "").strip()
    base: dict[str, Any] = {
        "lot_no": lot_no,
        "process_slip_no": process_slip_no,
        "lookup_key": lookup or None,
        "lookup_column": "LotNumber",
    }

    if not lookup:
        return {
            **base,
            "configured": True,
            "connected": False,
            "message": "伝票No（または LOT №）が未入力のため透過率DBを検索できません",
            "rows": [],
            "latest": None,
            "summary": [],
        }

    if not is_configured():
        return {
            **base,
            "configured": False,
            "message": "DB未設定（tropeel_transfer/.env の TROPEEL_DB_*）",
            "rows": [],
            "latest": None,
            "summary": [],
        }

    try:
        records = fetch_by_lot_number(lookup)
    except Exception as e:
        return {
            **base,
            "configured": True,
            "connected": False,
            "message": str(e),
            "rows": [],
            "latest": None,
            "summary": [],
        }

    def row_dict(r: TransparencyRow) -> dict:
        return {
            "instruction_no": r.instruction_no,
            "center": r.center,
            "of": r.of_value,
            "angle90": r.angle90,
            "measured_at": str(r.measured_at) if r.measured_at is not None else None,
        }

    latest = row_dict(records[0]) if records else None
    msg = None
    if not records:
        msg = f"透過率DBに LotNumber={lookup} のデータがありません"
    return {
        **base,
        "configured": True,
        "connected": True,
        "message": msg,
        "row_count": len(records),
        "latest": latest,
        "summary": _summary_from_latest(latest),
        "rows": [row_dict(r) for r in records],
    }
