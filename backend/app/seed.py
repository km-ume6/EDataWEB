"""Seed format versions, processes, and measurement items."""
from sqlalchemy.orm import Session

from .database import Base, SessionLocal, engine
from .format_config import FORMATS, FormatSpec
from .models import FormatVersion, MeasurementItem, ProcessDef

PROCESSES = [
    ("kako_irai", "加工依頼", "加工依頼", 1, None),
    ("entotsu", "円筒記録", "円筒記録", 2, "kako_irai"),
    ("slice", "スライス", "スライス", 3, "entotsu"),
    ("beveling", "ﾍﾞﾍﾞﾘﾝｸﾞ", "ﾍﾞﾍﾞﾘﾝｸﾞ", 4, "slice"),
    ("black", "Black処理", "Black処理", 5, "beveling"),
    ("edge_polish", "ｴｯｼﾞﾎﾟﾘｯｼｭ", "ｴｯｼﾞﾎﾟﾘｯｼｭ", 6, "black"),
    ("lap", "ラップ", "ラップ", 7, "edge_polish"),
    ("grinder", "グラインダー", "グラインダー", 8, "lap"),
    ("cmp", "CMP", "CMP", 9, "grinder"),
    ("senjo", "洗浄", "洗浄", 10, "cmp"),
    ("kensa", "検査", "検査", 11, "senjo"),
    ("edge_r", "エッジＲ測定", "エッジＲ測定", 12, "kensa"),
    ("kanri", "№管理表", "№管理表", 13, "edge_r"),
]

# (code, display_name, spec_center, spec_tolerance, spec_min, spec_max, rule_type,
#  excel_name_cell, excel_value_cell, excel_spec_cell, is_required)
KensaItemRow = tuple

NGK_KENSA_ITEMS: tuple[KensaItemRow, ...] = (
    ("diameter", "Diameter", 150, 0.2, None, None, "plus_minus", "C13", "W13", "K13", True),
    ("of", "OF", 47.5, 1, None, None, "plus_minus", "C14", "W14", "K14", True),
    ("sof", "SOF", 12, 2, None, None, "plus_minus", "C15", "W15", "K15", True),
    ("tof", "TOF", 12, 2, None, None, "plus_minus", "C16", "W16", "K16", True),
    ("fof", "FOF", 12, 2, None, None, "plus_minus", "C17", "W17", "K17", True),
    ("tv5", "TV5", 350, 20, None, None, "plus_minus", "C18", "W18", "K18", False),
    ("tra_365", "Tra.透過率365nm", None, None, None, 2.0, "max_only", "C35", None, "K35", False),
    ("bend_strength", "曲げ強度", None, None, 17.5, 27, "range", "C34", None, "K34", False),
)

EPC028_KENSA_ITEMS: tuple[KensaItemRow, ...] = (
    ("diameter", "Diameter", 150, 0.2, None, None, "plus_minus", "C13", "W13", "K13", True),
    ("of", "OF", 47.5, 1, None, None, "plus_minus", "C14", "W14", "K14", True),
    ("sof", "SOF", 12, 2, None, None, "plus_minus", "C15", "W15", "K15", True),
    ("tof", "TOF", 12, 2, None, None, "plus_minus", "C16", "W16", "K16", True),
    ("fof", "FOF", 12, 2, None, None, "plus_minus", "C17", "W17", "K17", True),
    ("tv5", "TV5", 350, 20, None, None, "plus_minus", "C18", "W18", "K18", False),
    ("tra_365", "Tra.透過率365nm", None, None, 35.0, 55.0, "range", "C35", None, "K35", False),
    ("bend_strength", "曲げ強度", None, None, 17.5, 27, "range", "C34", None, "K34", False),
)

# 044: WEBでは他工程/外部DB参照のため手入力必須にしない
EPC044_KENSA_ITEMS: tuple[KensaItemRow, ...] = (
    ("diameter", "Diameter", 200, 0.3, None, None, "plus_minus", "C13", "W13", "K13", False),
    ("of", "OF", 63.5, 1.5, None, None, "plus_minus", "C14", "W14", "K14", False),
    ("sof", "SOF", 15, 2.5, None, None, "plus_minus", "C15", "W15", "K15", False),
    ("tof", "TOF", 15, 2.5, None, None, "plus_minus", "C16", "W16", "K16", False),
    ("fof", "FOF", 15, 2.5, None, None, "plus_minus", "C17", "W17", "K17", False),
    ("tv5", "TV5（厚さ）", 535, 20, None, None, "plus_minus", "C18", "W18", "K18", False),
    ("tra_365", "Tra.透過率365nm", None, None, 35.0, 55.0, "range", "C35", None, "K35", False),
    ("bend_strength", "曲げ強度", None, None, 20.0, 30, "range", "C34", None, "K34", False),
)

KENSA_ITEMS_BY_CODE: dict[str, tuple[KensaItemRow, ...]] = {
    "NGK028-02": NGK_KENSA_ITEMS,
    "EPC028-01": EPC028_KENSA_ITEMS,
    "EPC044-01": EPC044_KENSA_ITEMS,
}

VALUE_CELL_PATCH = {
    "diameter": "W13",
    "of": "W14",
    "sof": "W15",
    "tof": "W16",
    "fof": "W17",
    "tv5": "W18",
    "tra_365": None,
    "bend_strength": None,
}


def kensa_items_for(format_code: str) -> tuple[KensaItemRow, ...]:
    return KENSA_ITEMS_BY_CODE.get(format_code, NGK_KENSA_ITEMS)


def _sync_kensa_items(db: Session, spec: FormatSpec) -> None:
    """既存フォーマットの検査測定項目を定義どおりに同期（規格・必須など）。"""
    kensa = (
        db.query(ProcessDef)
        .filter(ProcessDef.format_version_id == spec.id, ProcessDef.code == "kensa")
        .first()
    )
    if not kensa:
        return
    expected = {row[0]: row for row in kensa_items_for(spec.code)}
    items = db.query(MeasurementItem).filter(MeasurementItem.process_def_id == kensa.id).all()
    by_code = {i.code: i for i in items}
    changed = False
    for code, row in expected.items():
        item = by_code.get(code)
        if not item:
            continue
        updates = {
            "display_name": row[1],
            "spec_center": row[2],
            "spec_tolerance": row[3],
            "spec_min": row[4],
            "spec_max": row[5],
            "rule_type": row[6],
            "is_required": row[10],
        }
        for attr, val in updates.items():
            if getattr(item, attr) != val:
                setattr(item, attr, val)
                changed = True
    if changed:
        db.commit()


def _seed_format(db: Session, spec: FormatSpec) -> None:
    if db.get(FormatVersion, spec.id):
        _patch_measurement_cells(db, spec.id)
        _sync_kensa_items(db, spec)
        return

    db.add(
        FormatVersion(
            id=spec.id,
            code=spec.code,
            name=spec.name,
            version_no=spec.version_no,
        )
    )
    db.flush()

    proc_ids: dict[str, int] = {}
    for code, name, sheet, order, dep in PROCESSES:
        p = ProcessDef(
            format_version_id=spec.id,
            code=code,
            name=name,
            sheet_name=sheet,
            sort_order=order,
            depends_on_code=dep,
        )
        db.add(p)
        db.flush()
        proc_ids[code] = p.id

    kensa_id = proc_ids["kensa"]
    items = kensa_items_for(spec.code)
    for i, row in enumerate(items):
        db.add(
            MeasurementItem(
                process_def_id=kensa_id,
                code=row[0],
                display_name=row[1],
                spec_center=row[2],
                spec_tolerance=row[3],
                spec_min=row[4],
                spec_max=row[5],
                rule_type=row[6],
                excel_name_cell=row[7],
                excel_value_cell=row[8],
                excel_spec_cell=row[9],
                is_required=row[10],
                sort_order=i,
            )
        )
    db.commit()
    print(f"Seeded format: {spec.code}")


def _patch_measurement_cells(db: Session, format_version_id: str) -> None:
    kensa = (
        db.query(ProcessDef)
        .filter(ProcessDef.format_version_id == format_version_id, ProcessDef.code == "kensa")
        .first()
    )
    if not kensa:
        return
    items = db.query(MeasurementItem).filter(MeasurementItem.process_def_id == kensa.id).all()
    by_code = {i.code: i for i in items}
    changed = False
    for code, addr in VALUE_CELL_PATCH.items():
        item = by_code.get(code)
        if item and item.excel_value_cell != addr:
            item.excel_value_cell = addr
            changed = True
    if changed:
        db.commit()


def seed(db: Session) -> None:
    for spec in FORMATS:
        _seed_format(db, spec)


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
