from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session, joinedload

from ..format_config import DEFAULT_FORMAT_CODE, FORMATS_BY_CODE
from ..models import (
    AuditLog,
    FormatVersion,
    HeaderValue,
    Lot,
    MeasurementItem,
    MeasurementValue,
    ProcessDef,
    ProcessRecord,
)
from ..schemas import LotCreate, ProcessSaveIn, ProcessStatusOut
from .judgment import judge

PILOT_CODES = {"slice", "kensa"}


def list_formats(db: Session) -> list[FormatVersion]:
    return db.query(FormatVersion).order_by(FormatVersion.code).all()


def resolve_format(db: Session, format_code: str | None) -> FormatVersion:
    code = format_code or DEFAULT_FORMAT_CODE
    fv = db.query(FormatVersion).filter(FormatVersion.code == code).first()
    if not fv:
        raise HTTPException(404, f"品種（フォーマット）が見つかりません: {code}")
    return fv


def list_processes(db: Session, format_version_id: str) -> list[ProcessDef]:
    return (
        db.query(ProcessDef)
        .filter(ProcessDef.format_version_id == format_version_id)
        .order_by(ProcessDef.sort_order)
        .all()
    )


def get_process_by_code(db: Session, format_version_id: str, code: str) -> ProcessDef:
    p = (
        db.query(ProcessDef)
        .filter(ProcessDef.format_version_id == format_version_id, ProcessDef.code == code)
        .first()
    )
    if not p:
        raise HTTPException(404, f"Process not found: {code}")
    return p


def ensure_process_records(db: Session, lot: Lot) -> None:
    for proc in list_processes(db, lot.format_version_id):
        exists = (
            db.query(ProcessRecord)
            .filter(ProcessRecord.lot_id == lot.id, ProcessRecord.process_def_id == proc.id)
            .first()
        )
        if not exists:
            db.add(ProcessRecord(lot_id=lot.id, process_def_id=proc.id, status="draft"))
    db.flush()


def predecessor_completed(db: Session, lot_id: int, proc: ProcessDef) -> bool:
    if not proc.depends_on_code:
        return True
    pred = get_process_by_code(db, proc.format_version_id, proc.depends_on_code)
    rec = (
        db.query(ProcessRecord)
        .filter(ProcessRecord.lot_id == lot_id, ProcessRecord.process_def_id == pred.id)
        .first()
    )
    return rec is not None and rec.status == "completed"


def can_edit_process(db: Session, lot_id: int, proc: ProcessDef) -> bool:
    if proc.code not in PILOT_CODES:
        return False
    return predecessor_completed(db, lot_id, proc)


def create_lot(db: Session, data: LotCreate) -> Lot:
    fv = resolve_format(db, data.format_code)
    spec = FORMATS_BY_CODE.get(fv.code)
    instruction = data.instruction_no
    if not instruction and spec:
        instruction = spec.default_instruction_no

    existing = (
        db.query(Lot)
        .filter(Lot.format_version_id == fv.id, Lot.lot_no == data.lot_no)
        .first()
    )
    if existing:
        raise HTTPException(409, f"LOT already exists ({fv.code}): {data.lot_no}")

    lot = Lot(
        format_version_id=fv.id,
        lot_no=data.lot_no,
        product_code=data.product_code,
        instruction_no=instruction,
        customer_name=data.customer_name,
        mat_no=data.mat_no,
        process_slip_no=data.process_slip_no,
    )
    db.add(lot)
    db.flush()
    ensure_process_records(db, lot)
    for proc in list_processes(db, lot.format_version_id):
        if proc.code in PILOT_CODES:
            continue
        rec = get_or_create_record(db, lot.id, proc)
        rec.status = "completed"
        rec.completed_at = datetime.utcnow()
    db.add(AuditLog(lot_id=lot.id, action="lot_created", detail=f"{fv.code}:{data.lot_no}"))
    db.commit()
    db.refresh(lot)
    return lot


def lot_process_statuses(db: Session, lot: Lot) -> list[ProcessStatusOut]:
    records = {
        r.process_def_id: r
        for r in db.query(ProcessRecord).filter(ProcessRecord.lot_id == lot.id).all()
    }
    result = []
    for proc in list_processes(db, lot.format_version_id):
        rec = records.get(proc.id)
        status = rec.status if rec else "draft"
        result.append(
            ProcessStatusOut(
                process_code=proc.code,
                process_name=proc.name,
                status=status,
                sort_order=proc.sort_order,
                can_edit=can_edit_process(db, lot.id, proc) and proc.code in PILOT_CODES,
            )
        )
    return result


def get_or_create_record(db: Session, lot_id: int, proc: ProcessDef) -> ProcessRecord:
    rec = (
        db.query(ProcessRecord)
        .filter(ProcessRecord.lot_id == lot_id, ProcessRecord.process_def_id == proc.id)
        .first()
    )
    if not rec:
        rec = ProcessRecord(lot_id=lot_id, process_def_id=proc.id, status="draft")
        db.add(rec)
        db.flush()
    return rec


def _header_map(rec: ProcessRecord) -> dict[str, str | None]:
    return {h.field_code: h.value_text for h in rec.header_values}


def get_process_form(db: Session, lot_id: int, process_code: str) -> dict:
    lot = db.get(Lot, lot_id)
    if not lot:
        raise HTTPException(404, "LOT not found")
    proc = get_process_by_code(db, lot.format_version_id, process_code)
    rec = get_or_create_record(db, lot_id, proc)
    items = (
        db.query(MeasurementItem)
        .filter(MeasurementItem.process_def_id == proc.id)
        .order_by(MeasurementItem.sort_order)
        .all()
    )
    mv_map = {mv.measurement_item_id: mv for mv in rec.measurement_values}
    measurement_out = []
    for item in items:
        mv = mv_map.get(item.id)
        measurement_out.append(
            {
                "code": item.code,
                "display_name": item.display_name,
                "spec_center": item.spec_center,
                "spec_tolerance": item.spec_tolerance,
                "spec_min": item.spec_min,
                "spec_max": item.spec_max,
                "rule_type": item.rule_type,
                "measured_value": mv.measured_value if mv else None,
                "pass_fail": mv.pass_fail if mv else None,
                "is_required": item.is_required,
            }
        )
    headers = _header_map(rec)
    fv = db.get(FormatVersion, lot.format_version_id)
    if process_code == "slice":
        headers.setdefault("lot_no", lot.lot_no)
        headers.setdefault("instruction_no", lot.instruction_no)
        headers.setdefault("customer_name", lot.customer_name)
        headers.setdefault("process_slip_no", lot.process_slip_no)
    if process_code == "kensa":
        headers.setdefault("lot_no", lot.lot_no)
        headers.setdefault("product_code", lot.product_code)
        headers.setdefault("process_slip_no", lot.process_slip_no)
    return {
        "lot_id": lot.id,
        "lot_no": lot.lot_no,
        "process_slip_no": lot.process_slip_no,
        "format_code": fv.code if fv else "",
        "process_code": proc.code,
        "process_name": proc.name,
        "status": rec.status,
        "can_edit": can_edit_process(db, lot_id, proc),
        "headers": headers,
        "measurement_items": measurement_out,
        "input_qty": int(headers["input_qty"]) if headers.get("input_qty") else None,
        "good_qty": int(headers["good_qty"]) if headers.get("good_qty") else None,
        "defect_qty": int(headers["defect_qty"]) if headers.get("defect_qty") else None,
    }


def _set_header(rec: ProcessRecord, field_code: str, value: str | None) -> None:
    hv = next((h for h in rec.header_values if h.field_code == field_code), None)
    if hv:
        hv.value_text = value
    else:
        rec.header_values.append(HeaderValue(field_code=field_code, value_text=value))


def save_process(db: Session, lot_id: int, process_code: str, data: ProcessSaveIn) -> ProcessRecord:
    lot = db.get(Lot, lot_id)
    if not lot:
        raise HTTPException(404, "LOT not found")
    proc = get_process_by_code(db, lot.format_version_id, process_code)
    if proc.code not in PILOT_CODES:
        raise HTTPException(400, "Process not enabled in pilot")
    if not can_edit_process(db, lot_id, proc):
        raise HTTPException(409, "Previous process not completed or edit not allowed")

    rec = get_or_create_record(db, lot_id, proc)
    if rec.status == "completed" and data.complete:
        raise HTTPException(400, "Already completed")

    if data.operator_name:
        rec.operator_name = data.operator_name

    for h in data.headers:
        _set_header(rec, h.field_code, h.value)

    if process_code == "kensa":
        if data.input_qty is not None:
            _set_header(rec, "input_qty", str(data.input_qty))
        if data.good_qty is not None:
            _set_header(rec, "good_qty", str(data.good_qty))
        if data.defect_qty is not None:
            _set_header(rec, "defect_qty", str(data.defect_qty))
        if data.complete:
            if data.input_qty is None or data.good_qty is None:
                raise HTTPException(422, "投入数・良品数は必須です")
            if data.good_qty > data.input_qty:
                raise HTTPException(422, "良品数は投入数以下である必要があります")

    items = (
        db.query(MeasurementItem)
        .filter(MeasurementItem.process_def_id == proc.id)
        .all()
    )
    item_by_code = {i.code: i for i in items}
    mv_map = {mv.measurement_item_id: mv for mv in rec.measurement_values}

    for m in data.measurements:
        item = item_by_code.get(m.item_code)
        if not item:
            continue
        pf = judge(item, m.measured_value)
        mv = mv_map.get(item.id)
        if mv:
            mv.measured_value = m.measured_value
            mv.pass_fail = pf
        else:
            db.add(
                MeasurementValue(
                    process_record_id=rec.id,
                    measurement_item_id=item.id,
                    measured_value=m.measured_value,
                    pass_fail=pf,
                )
            )

    if data.complete:
        db.flush()
        db.refresh(rec)
        fv = lot.format_version
        fmt_code = fv.code if fv else ""
        # EPC044: 測定項目は帳票参照/外部DB。WEB入力は数量・ヘッダのみ
        skip_measure_check = process_code == "kensa" and fmt_code == "EPC044-01"
        if not skip_measure_check:
            required = [i for i in items if i.is_required]
            mv_all = {mv.measurement_item_id: mv for mv in rec.measurement_values}
            missing = [
                i.display_name
                for i in required
                if not mv_all.get(i.id) or mv_all[i.id].measured_value is None
            ]
            if missing and process_code == "kensa":
                raise HTTPException(422, f"必須測定未入力: {', '.join(missing)}")
        if process_code == "slice":
            if not lot.lot_no:
                raise HTTPException(422, "LOT № が必要です")
        rec.status = "completed"
        rec.completed_at = datetime.utcnow()

    if process_code == "slice" and data.headers:
        for h in data.headers:
            if h.field_code == "process_slip_no" and h.value:
                lot.process_slip_no = h.value
            if h.field_code == "customer_name" and h.value:
                lot.customer_name = h.value

    if process_code == "kensa" and data.headers:
        for h in data.headers:
            if h.field_code == "process_slip_no" and h.value is not None:
                lot.process_slip_no = h.value.strip() or None
            if h.field_code == "product_code" and h.value:
                lot.product_code = h.value

    rec.updated_at = datetime.utcnow()
    db.add(AuditLog(lot_id=lot_id, action="process_saved", detail=f"{process_code} complete={data.complete}"))
    db.commit()
    db.refresh(rec)
    return rec


def list_alerts(db: Session, format_code: str | None = None) -> list[dict]:
    alerts = []
    threshold = datetime.utcnow() - timedelta(hours=24)
    q = (
        db.query(ProcessRecord)
        .options(
            joinedload(ProcessRecord.lot).joinedload(Lot.format_version),
            joinedload(ProcessRecord.process),
        )
        .join(Lot)
        .join(ProcessDef)
        .filter(ProcessRecord.status == "draft", ProcessDef.code.in_(PILOT_CODES))
    )
    if format_code:
        fv = resolve_format(db, format_code)
        q = q.filter(Lot.format_version_id == fv.id)
    records = q.all()
    for rec in records:
        fmt = rec.lot.format_version.code if rec.lot.format_version else ""
        if rec.created_at.replace(tzinfo=None) < threshold:
            alerts.append(
                {
                    "lot_id": rec.lot_id,
                    "lot_no": rec.lot.lot_no,
                    "format_code": fmt,
                    "process_code": rec.process.code,
                    "process_name": rec.process.name,
                    "message": f"[{fmt}] {rec.process.name} が下書きのまま24時間超過",
                    "severity": "warning",
                }
            )
        proc = rec.process
        if proc.code == "kensa":
            items = db.query(MeasurementItem).filter(
                MeasurementItem.process_def_id == proc.id, MeasurementItem.is_required == True
            ).all()
            mv_map = {mv.measurement_item_id: mv for mv in rec.measurement_values}
            missing = [i for i in items if not mv_map.get(i.id) or mv_map[i.id].measured_value is None]
            if missing and rec.created_at.replace(tzinfo=None) < datetime.utcnow() - timedelta(hours=1):
                alerts.append(
                    {
                        "lot_id": rec.lot_id,
                        "lot_no": rec.lot.lot_no,
                        "format_code": fmt,
                        "process_code": proc.code,
                        "process_name": proc.name,
                        "message": f"[{fmt}] 検査: 必須測定 {len(missing)} 件未入力",
                        "severity": "info",
                    }
                )
    return alerts
