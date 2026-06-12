"""SQL Server 平坦度 DB（tropeel_transfer と同じ Flatness_Measurements）."""
from __future__ import annotations

import os
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

TROPEEL_ENV_PATH = Path(r"c:\workspeace\python\tropeel_transfer\.env")


@dataclass
class DbEnv:
    server: str
    database: str
    user: str
    password: str


def load_tropeel_env() -> None:
    """tropeel_transfer の .env を読み込む（OS 環境変数は上書きしない）。"""
    p = TROPEEL_ENV_PATH
    if not p.is_file():
        return
    try:
        raw = p.read_text(encoding="utf-8-sig")
    except OSError:
        return
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        key, _, val = s.partition("=")
        key = key.strip()
        if not key or (os.environ.get(key) or "").strip():
            continue
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        os.environ[key] = val


def db_env_from_os() -> DbEnv:
    load_tropeel_env()
    return DbEnv(
        server=os.environ.get("TROPEEL_DB_SERVER", "").strip(),
        database=os.environ.get("TROPEEL_DB_NAME", "").strip(),
        user=os.environ.get("TROPEEL_DB_USER", "").strip(),
        password=os.environ.get("TROPEEL_DB_PASSWORD", "").strip(),
    )


def is_configured(env: DbEnv | None = None) -> bool:
    e = env or db_env_from_os()
    return bool(e.server and e.database and e.user and e.password)


def _connection_string(env: DbEnv, driver: str) -> str:
    return (
        f"DRIVER={{{driver}}};"
        f"SERVER={env.server};"
        f"DATABASE={env.database};"
        f"UID={env.user};"
        f"PWD={env.password};"
        "TrustServerCertificate=yes;"
    )


@contextmanager
def connect(env: DbEnv | None = None) -> Iterator[Any]:
    import pyodbc

    e = env or db_env_from_os()
    if not is_configured(e):
        raise ValueError(
            "平坦度DB未設定。tropeel_transfer の .env に TROPEEL_DB_* を設定してください。"
        )
    last_err: Exception | None = None
    conn = None
    for driver in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server"):
        try:
            conn = pyodbc.connect(_connection_string(e, driver), timeout=30)
            break
        except pyodbc.Error as ex:
            last_err = ex
            conn = None
    if conn is None:
        raise RuntimeError("SQL Server（平坦度DB）に接続できません。") from last_err
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@dataclass
class FlatnessRow:
    id: int
    measured_at: Any
    lot_no: str
    no: Any
    ttv: float | None
    ltv5: float | None
    ltv5_pwi: float | None
    bow: float | None
    warp: float | None
    tir: float | None
    ltir: float | None


def flatness_lot_prefix(process_slip_no: str) -> str:
    """伝票Noの先頭6文字で平坦度DBの LOT番号（例: 777777-1）を束ねる。"""
    return (process_slip_no or "").strip()[:6]


def fetch_by_lot(lot_no: str) -> list[FlatnessRow]:
    """後方互換: 伝票Noとして先頭6文字プレフィックス検索。"""
    return fetch_by_slip_prefix(lot_no)


def fetch_by_slip_prefix(process_slip_no: str) -> list[FlatnessRow]:
    """伝票No先頭6文字で LOT番号を検索（777777 → 777777-1, 777777-2 …）。"""
    slip = (process_slip_no or "").strip()
    prefix = flatness_lot_prefix(slip)
    if not prefix:
        return []

    sql = (
        "SELECT ID, 測定日, LOT番号, [No], TTV, LTV5, LTV5_PWI, Bow, Warp, TIR, LTIR "
        "FROM Flatness_Measurements "
        "WHERE LTRIM(RTRIM(LOT番号)) LIKE ? "
        "ORDER BY LOT番号 ASC, ID ASC"
    )
    pattern = prefix + "%"

    def _rows_from_cursor(cur) -> list[FlatnessRow]:
        out: list[FlatnessRow] = []
        for row in cur.fetchall():
            out.append(
                FlatnessRow(
                    id=int(row[0]),
                    measured_at=row[1],
                    lot_no=str(row[2] or "").strip(),
                    no=row[3],
                    ttv=_to_float(row[4]),
                    ltv5=_to_float(row[5]),
                    ltv5_pwi=_to_float(row[6]),
                    bow=_to_float(row[7]),
                    warp=_to_float(row[8]),
                    tir=_to_float(row[9]),
                    ltir=_to_float(row[10]),
                )
            )
        return out

    with connect() as conn:
        cur = conn.cursor()
        return _rows_from_cursor(cur.execute(sql, (pattern,)))


def _to_float(v: Any) -> float | None:
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None
