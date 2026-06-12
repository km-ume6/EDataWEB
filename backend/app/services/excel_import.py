"""Import existing 電子データ xlsx into DB."""
from __future__ import annotations

import json
from pathlib import Path

import openpyxl
from sqlalchemy.orm import Session

from ..format_config import DEFAULT_FORMAT_CODE, FORMATS_BY_CODE
from ..models import HeaderValue, Lot, MeasurementItem, MeasurementValue, ProcessDef, ProcessRecord
from .excel_utils import safe_get
from .judgment import judge
from .lot_service import ensure_process_records, resolve_format

MAPPING_PATH = Path(__file__).resolve().parents[3] / "docs" / "cell-db-mapping.json"

PILOT_SHEETS = {"スライス": "slice", "検査": "kensa"}


def _cell_value(ws, addr: str):
    if not addr:
        return None
    return safe_get(ws, addr)


def _load_mapping() -> dict:
    return json.loads(MAPPING_PATH.read_text(encoding="utf-8"))


def _detect_format_code(instruction_no: str | None) -> str:
    if instruction_no and instruction_no.strip() in FORMATS_BY_CODE:
        return instruction_no.strip()
    return DEFAULT_FORMAT_CODE


def import_workbook(db: Session, file_path: Path, format_code: str | None = None) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    sheets_processed: list[str] = []

    wb = openpyxl.load_workbook(file_path, data_only=True)
    mapping = _load_mapping()
    proc_map = {p["sheet_name"]: p for p in mapping["processes"]}

    lot_no = None
    product_code = None
    instruction_no = None
    customer_name = None

    for sheet_name in ("検査", "スライス", "加工依頼"):
        if sheet_name not in wb.sheetnames:
            continue
        ws = wb[sheet_name]
        pinfo = proc_map.get(sheet_name, {})
        for hf in pinfo.get("header_fields", []):
            if hf["db_field"] == "lot_no":
                v = _cell_value(ws, hf["value_cell"])
                if v is not None and str(v).strip() not in ("", "0", "-"):
                    lot_no = str(v).strip()
            if hf["db_field"] == "product_code":
                v = _cell_value(ws, hf["value_cell"])
                if v:
                    product_code = str(v).strip()
            if hf["db_field"] == "instruction_no":
                v = _cell_value(ws, hf["value_cell"])
                if v:
                    instruction_no = str(v).strip()
            if hf["db_field"] == "customer_name":
                v = _cell_value(ws, hf["value_cell"])
                if v:
                    customer_name = str(v).strip()

    if "スライス" in wb.sheetnames:
        m3 = _cell_value(wb["スライス"], "M3")
        if m3 and str(m3).strip():
            instruction_no = str(m3).strip()

    resolved_format = format_code or _detect_format_code(instruction_no)
    fv = resolve_format(db, resolved_format)
    if instruction_no is None:
        spec = FORMATS_BY_CODE.get(fv.code)
        instruction_no = spec.default_instruction_no if spec else fv.code

    if not lot_no or lot_no == "0":
        lot_no = f"IMPORT-{instruction_no or Path(file_path).stem}"
        warnings.append(f"LOT № が空のため {lot_no} として登録します")

    lot = (
        db.query(Lot)
        .filter(Lot.format_version_id == fv.id, Lot.lot_no == lot_no)
        .first()
    )
    if not lot:
        lot = Lot(
            format_version_id=fv.id,
            lot_no=lot_no,
            product_code=product_code,
            instruction_no=instruction_no,
            customer_name=customer_name,
        )
        db.add(lot)
        db.flush()
        ensure_process_records(db, lot)
    else:
        ensure_process_records(db, lot)
        warnings.append(f"LOT {lot_no} ({fv.code}) は既存のため更新します")

    for sheet_name, code in PILOT_SHEETS.items():
        if sheet_name not in wb.sheetnames:
            warnings.append(f"シートなし: {sheet_name}")
            continue
        ws = wb[sheet_name]
        proc = (
            db.query(ProcessDef)
            .filter(ProcessDef.format_version_id == fv.id, ProcessDef.code == code)
            .first()
        )
        if not proc:
            errors.append(f"Process master missing: {code}")
            continue

        rec = (
            db.query(ProcessRecord)
            .filter(ProcessRecord.lot_id == lot.id, ProcessRecord.process_def_id == proc.id)
            .first()
        )
        if not rec:
            rec = ProcessRecord(lot_id=lot.id, process_def_id=proc.id, status="draft")
            db.add(rec)
            db.flush()
        else:
            db.refresh(rec)

        pinfo = proc_map.get(sheet_name, {})
        for hf in pinfo.get("header_fields", []):
            val = _cell_value(ws, hf["value_cell"])
            if val is not None:
                hv = next((h for h in rec.header_values if h.field_code == hf["db_field"]), None)
                if hv:
                    hv.value_text = str(val)
                else:
                    rec.header_values.append(
                        HeaderValue(field_code=hf["db_field"], value_text=str(val))
                    )

        if code == "kensa":
            for field, cell in (("input_qty", "C10"), ("good_qty", "G10"), ("defect_qty", "K10")):
                val = _cell_value(ws, cell)
                if val is not None:
                    try:
                        num = str(int(float(val)))
                        hv = next((h for h in rec.header_values if h.field_code == field), None)
                        if hv:
                            hv.value_text = num
                        else:
                            rec.header_values.append(HeaderValue(field_code=field, value_text=num))
                    except (TypeError, ValueError):
                        pass
            if not product_code:
                n2 = _cell_value(ws, "N2")
                if n2 and str(n2).strip() not in ("", "0"):
                    product_code = str(n2).strip()
                    lot.product_code = product_code

            items = (
                db.query(MeasurementItem)
                .filter(MeasurementItem.process_def_id == proc.id)
                .all()
            )
            for item in items:
                if not item.excel_value_cell:
                    continue
                val = _cell_value(ws, item.excel_value_cell)
                if val is None or (isinstance(val, str) and not val.strip()):
                    continue
                try:
                    measured = float(val)
                except (TypeError, ValueError):
                    warnings.append(f"{item.display_name}: 数値変換不可 ({val})")
                    continue
                pf = judge(item, measured)
                mv = next(
                    (m for m in rec.measurement_values if m.measurement_item_id == item.id),
                    None,
                )
                if mv:
                    mv.measured_value = measured
                    mv.pass_fail = pf
                else:
                    db.add(
                        MeasurementValue(
                            process_record_id=rec.id,
                            measurement_item_id=item.id,
                            measured_value=measured,
                            pass_fail=pf,
                        )
                    )

        sheets_processed.append(sheet_name)

    db.commit()
    wb.close()
    return {
        "success": len(errors) == 0,
        "lot_no": lot_no,
        "lot_id": lot.id,
        "format_code": fv.code,
        "sheets_processed": sheets_processed,
        "errors": errors,
        "warnings": warnings,
    }
