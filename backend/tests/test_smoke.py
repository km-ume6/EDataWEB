"""API smoke tests for 電子データ WEB."""
from datetime import datetime

from app.database import SessionLocal
from app.schemas import HeaderFieldIn, LotCreate, MeasurementIn, ProcessSaveIn
from app.services import excel_export, excel_import, lot_service
from pathlib import Path

TEMPLATE = Path(r"c:\workspeace\電子データ入力漏れ対策\共有ファイル　NGK028-02.xlsx")


def main():
    db = SessionLocal()
    lot_no = f"SMOKE-{datetime.now().strftime('%H%M%S')}"
    lot = lot_service.create_lot(
        db,
        LotCreate(lot_no=lot_no, product_code="NY6T04335M6acPF", customer_name="日本ガイシ"),
    )
    assert lot.id
    lot_service.save_process(
        db,
        lot.id,
        "slice",
        ProcessSaveIn(
            operator_name="test",
            complete=True,
            headers=[HeaderFieldIn(field_code="process_slip_no", value="P1")],
        ),
    )
    lot_service.save_process(
        db,
        lot.id,
        "kensa",
        ProcessSaveIn(
            operator_name="test",
            complete=True,
            input_qty=10,
            good_qty=10,
            defect_qty=0,
            measurements=[
                MeasurementIn(item_code="diameter", measured_value=150.0),
                MeasurementIn(item_code="of", measured_value=47.5),
                MeasurementIn(item_code="sof", measured_value=12.0),
                MeasurementIn(item_code="tof", measured_value=12.0),
                MeasurementIn(item_code="fof", measured_value=12.0),
            ],
        ),
    )
    path = excel_export.export_lot_xlsx(db, lot.id)
    assert path.exists(), "export file missing"

    if TEMPLATE.exists():
        imp = excel_import.import_workbook(db, TEMPLATE)
        assert imp["success"], imp.get("errors")
        print("import ok", imp["lot_no"], imp["sheets_processed"])

    alerts = lot_service.list_alerts(db)
    print("smoke ok", lot.lot_no, path.name, "alerts", len(alerts))
    db.close()


if __name__ == "__main__":
    main()
