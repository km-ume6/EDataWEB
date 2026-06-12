"""打合せデモ用: アラートが表示されるテスト LOT を投入する。

使い方:
  cd backend
  python -m scripts.seed_alert_demo
"""
from __future__ import annotations

from datetime import datetime, timedelta

from app.database import SessionLocal
from app.models import Lot, ProcessDef, ProcessRecord
from app.schemas import LotCreate
from app.services import lot_service

PREFIX = "【テスト】打合せ"

DEMO_LOTS: tuple[dict, ...] = (
    {
        "lot_no": f"{PREFIX}-スライス24h",
        "format_code": "EPC044-01",
        "product_code": "DEMO-SLICE",
        "customer_name": "★打合せデモ（削除可）",
        "process_slip_no": "DEMO-S01",
        "process_code": "slice",
        "age_hours": 25,
        "note": "下書き24時間超過（スライス）",
    },
    {
        "lot_no": f"{PREFIX}-検査24h",
        "format_code": "EPC044-01",
        "product_code": "DEMO-KENSA-OLD",
        "customer_name": "★打合せデモ（削除可）",
        "process_slip_no": "DEMO-K01",
        "process_code": "kensa",
        "age_hours": 25,
        "note": "下書き24時間超過（検査）",
    },
    {
        "lot_no": f"{PREFIX}-検査未入力",
        "format_code": "EPC044-01",
        "product_code": "DEMO-KENSA-MISS",
        "customer_name": "★打合せデモ（削除可）",
        "process_slip_no": "DEMO-K02",
        "process_code": "kensa",
        "age_hours": 2,
        "note": "検査必須測定未入力（1時間超）",
    },
    {
        "lot_no": f"{PREFIX}-028スライス24h",
        "format_code": "EPC028-01",
        "product_code": "DEMO-028",
        "customer_name": "★打合せデモ（削除可）",
        "process_slip_no": "DEMO-028",
        "process_code": "slice",
        "age_hours": 30,
        "note": "EPC028 品種切替確認用",
    },
)


def _delete_if_exists(db, lot_no: str, format_code: str) -> None:
    fv = lot_service.resolve_format(db, format_code)
    lot = db.query(Lot).filter(Lot.format_version_id == fv.id, Lot.lot_no == lot_no).first()
    if lot:
        db.delete(lot)
        db.commit()


def _backdate_process(db, lot_id: int, process_code: str, hours_ago: float) -> None:
    lot = db.get(Lot, lot_id)
    proc = (
        db.query(ProcessDef)
        .filter(ProcessDef.format_version_id == lot.format_version_id, ProcessDef.code == process_code)
        .first()
    )
    rec = (
        db.query(ProcessRecord)
        .filter(ProcessRecord.lot_id == lot_id, ProcessRecord.process_def_id == proc.id)
        .first()
    )
    if not rec:
        raise RuntimeError(f"process_record not found: {process_code}")
    t = datetime.utcnow() - timedelta(hours=hours_ago)
    rec.status = "draft"
    rec.completed_at = None
    rec.created_at = t
    rec.updated_at = t


def seed_alert_demo() -> None:
    db = SessionLocal()
    try:
        created: list[str] = []
        for spec in DEMO_LOTS:
            _delete_if_exists(db, spec["lot_no"], spec["format_code"])
            lot = lot_service.create_lot(
                db,
                LotCreate(
                    lot_no=spec["lot_no"],
                    format_code=spec["format_code"],
                    product_code=spec["product_code"],
                    customer_name=spec["customer_name"],
                    process_slip_no=spec["process_slip_no"],
                ),
            )
            _backdate_process(db, lot.id, spec["process_code"], spec["age_hours"])
            db.commit()
            created.append(f"  - [{spec['format_code']}] {spec['lot_no']} … {spec['note']}")

        alerts_epc = lot_service.list_alerts(db, format_code="EPC044-01")
        alerts_028 = lot_service.list_alerts(db, format_code="EPC028-01")

        print("打合せデモ用 LOT を登録しました:\n" + "\n".join(created))
        print(f"\nEPC044-01 アラート {len(alerts_epc)} 件:")
        for a in alerts_epc:
            print(f"  · {a['lot_no']} — {a['message']}")
        print(f"\nEPC028-01 アラート {len(alerts_028)} 件:")
        for a in alerts_028:
            print(f"  · {a['lot_no']} — {a['message']}")
        print("\nトップ: http://127.0.0.1:8080/ （品種タブで切替）")
    finally:
        db.close()


if __name__ == "__main__":
    seed_alert_demo()
