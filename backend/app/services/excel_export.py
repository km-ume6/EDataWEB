"""Export LOT data to xlsx using unified template."""
from __future__ import annotations

import os
import re
import shutil
import stat
from datetime import datetime
from pathlib import Path

import openpyxl
from sqlalchemy.orm import Session, joinedload

from ..format_config import FORMATS_BY_ID
from ..models import Lot, MeasurementItem, ProcessDef, ProcessRecord
from .excel_utils import safe_set

EXPORT_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "exports"

PILOT_SHEETS = {"slice": "スライス", "kensa": "検査"}


def _template_for_lot(lot: Lot) -> Path:
    spec = FORMATS_BY_ID.get(lot.format_version_id)
    if spec and spec.template_path and spec.template_path.exists():
        return spec.template_path
    raise FileNotFoundError(f"Template not found for format: {lot.format_version_id}")


def export_lot_xlsx(db: Session, lot_id: int) -> Path:
    lot = (
        db.query(Lot)
        .options(
            joinedload(Lot.process_records).joinedload(ProcessRecord.header_values),
            joinedload(Lot.process_records).joinedload(ProcessRecord.measurement_values),
        )
        .filter(Lot.id == lot_id)
        .first()
    )
    if not lot:
        raise FileNotFoundError("LOT not found")

    template = _template_for_lot(lot)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    fmt = FORMATS_BY_ID.get(lot.format_version_id)
    fmt_tag = fmt.code.replace("-", "") if fmt else "fmt"
    safe_name = re.sub(r"[^\w\-]", "_", lot.lot_no) or f"lot_{lot_id}"
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = EXPORT_DIR / f"{fmt_tag}_{safe_name}_{ts}_export.xlsx"
    shutil.copy2(template, out_path)
    os.chmod(out_path, stat.S_IWRITE | stat.S_IREAD)

    wb = openpyxl.load_workbook(out_path)
    records = {r.process_def_id: r for r in lot.process_records}

    for code, sheet_name in PILOT_SHEETS.items():
        if sheet_name not in wb.sheetnames:
            continue
        ws = wb[sheet_name]
        proc = (
            db.query(ProcessDef)
            .filter(ProcessDef.format_version_id == lot.format_version_id, ProcessDef.code == code)
            .first()
        )
        if not proc:
            continue
        rec = records.get(proc.id)
        if not rec:
            continue

        if code == "slice":
            if lot.instruction_no:
                safe_set(ws, "M3", lot.instruction_no)
            if lot.customer_name:
                safe_set(ws, "M4", lot.customer_name)
            safe_set(ws, "M5", lot.lot_no)
            if lot.process_slip_no:
                safe_set(ws, "M6", lot.process_slip_no)

        if code == "kensa":
            safe_set(ws, "N4", lot.lot_no)
            if lot.product_code:
                safe_set(ws, "N7", lot.product_code)
            hmap = {h.field_code: h.value_text for h in rec.header_values}

            for cell, key in (("C10", "input_qty"), ("G10", "good_qty"), ("K10", "defect_qty")):
                raw = hmap.get(key)
                if raw is None:
                    continue
                try:
                    safe_set(ws, cell, int(float(str(raw).strip())))
                except (TypeError, ValueError):
                    pass

            items = (
                db.query(MeasurementItem)
                .filter(MeasurementItem.process_def_id == proc.id)
                .all()
            )
            mv_map = {mv.measurement_item_id: mv for mv in rec.measurement_values}
            for item in items:
                if not item.excel_value_cell:
                    continue
                mv = mv_map.get(item.id)
                if mv and mv.measured_value is not None:
                    safe_set(ws, item.excel_value_cell, mv.measured_value)

    wb.save(out_path)
    wb.close()
    return out_path
