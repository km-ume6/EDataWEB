from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class LotCreate(BaseModel):
    lot_no: str
    format_code: str = "EPC028-01"
    product_code: str | None = None
    instruction_no: str | None = None
    customer_name: str | None = None
    mat_no: str | None = None
    process_slip_no: str | None = None


class FormatOut(BaseModel):
    id: str
    code: str
    name: str
    series: str = ""
    version_no: int
    default_instruction_no: str | None = None

    model_config = {"from_attributes": True}


class LotOut(BaseModel):
    id: int
    lot_no: str
    format_code: str
    product_code: str | None
    instruction_no: str | None
    customer_name: str | None
    process_slip_no: str | None = None
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ProcessStatusOut(BaseModel):
    process_code: str
    process_name: str
    status: str
    sort_order: int
    can_edit: bool


class LotDetailOut(LotOut):
    processes: list[ProcessStatusOut] = []


class HeaderFieldIn(BaseModel):
    field_code: str
    value: str | None = None


class MeasurementIn(BaseModel):
    item_code: str
    measured_value: float | None = None


class ProcessSaveIn(BaseModel):
    operator_name: str | None = None
    headers: list[HeaderFieldIn] = []
    measurements: list[MeasurementIn] = []
    complete: bool = False
    input_qty: int | None = None
    good_qty: int | None = None
    defect_qty: int | None = None


class MeasurementItemOut(BaseModel):
    code: str
    display_name: str
    spec_center: float | None
    spec_tolerance: float | None
    spec_min: float | None
    spec_max: float | None
    rule_type: str
    measured_value: float | None = None
    pass_fail: str | None = None
    is_required: bool

    model_config = {"from_attributes": True}


class ProcessFormOut(BaseModel):
    lot_id: int
    lot_no: str
    process_slip_no: str | None = None
    format_code: str = ""
    process_code: str
    process_name: str
    status: str
    can_edit: bool
    headers: dict[str, str | None] = {}
    measurement_items: list[MeasurementItemOut] = []
    input_qty: int | None = None
    good_qty: int | None = None
    defect_qty: int | None = None


class AlertOut(BaseModel):
    lot_id: int
    lot_no: str
    format_code: str = ""
    process_code: str
    process_name: str
    message: str
    severity: str = "warning"


class ImportReportOut(BaseModel):
    success: bool
    lot_no: str | None
    lot_id: int | None = None
    format_code: str | None = None
    sheets_processed: list[str]
    errors: list[str] = []
    warnings: list[str] = []


class ExportOut(BaseModel):
    filename: str
    message: str


class FlatnessSummaryItem(BaseModel):
    key: str
    label: str
    spec: str
    unit: str
    rule: str
    value: float | None = None
    pass_fail: str | None = None
    note: str | None = None


class FlatnessViewOut(BaseModel):
    configured: bool
    connected: bool | None = None
    message: str | None = None
    lot_no: str
    process_slip_no: str | None = None
    flatness_lookup_key: str | None = None
    row_count: int = 0
    summary: list[FlatnessSummaryItem] = []
    highlights: list[dict] = []
    rows: list[dict] = []


class TransparencySummaryItem(BaseModel):
    key: str
    label: str
    spec: str
    unit: str
    value: float | None = None
    pass_fail: str | None = None


class TransparencyRowOut(BaseModel):
    instruction_no: str | None = None
    center: float | None = None
    of: float | None = None
    angle90: float | None = None
    measured_at: str | None = None


class TransparencyViewOut(BaseModel):
    configured: bool
    connected: bool | None = None
    message: str | None = None
    lot_no: str
    process_slip_no: str | None = None
    lookup_key: str | None = None
    lookup_column: str = "LotNumber"
    row_count: int = 0
    latest: TransparencyRowOut | None = None
    summary: list[TransparencySummaryItem] = []
    rows: list[TransparencyRowOut] = []


class ThicknessRowOut(BaseModel):
    label: str
    count: int
    positions: list[float | None]
    row_max: float | None = None
    row_range: float | None = None
    pass_fail: str | None = None


class ThicknessViewOut(BaseModel):
    configured: bool
    connected: bool | None = None
    message: str | None = None
    lot_no: str
    process_slip_no: str | None = None
    lookup_key: str | None = None
    lookup_column: str = "LOTNo"
    spec: str = "535 ± 20"
    unit: str = "μm"
    row_count: int = 0
    position_labels: list[str] = []
    rows: list[ThicknessRowOut] = []
    overall_max: float | None = None
    overall_min: float | None = None
    overall_range: float | None = None
    pass_fail: str | None = None
