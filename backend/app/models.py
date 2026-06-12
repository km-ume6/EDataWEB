from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class FormatVersion(Base):
    __tablename__ = "format_version"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    code: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, default=1)

    processes: Mapped[list["ProcessDef"]] = relationship(back_populates="format_version")


class ProcessDef(Base):
    __tablename__ = "process_def"
    __table_args__ = (UniqueConstraint("format_version_id", "code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    format_version_id: Mapped[str] = mapped_column(ForeignKey("format_version.id"))
    code: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    sheet_name: Mapped[str] = mapped_column(String, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)
    depends_on_code: Mapped[str | None] = mapped_column(String, nullable=True)

    format_version: Mapped["FormatVersion"] = relationship(back_populates="processes")
    measurement_items: Mapped[list["MeasurementItem"]] = relationship(back_populates="process")


class MeasurementItem(Base):
    __tablename__ = "measurement_item"
    __table_args__ = (UniqueConstraint("process_def_id", "code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    process_def_id: Mapped[int] = mapped_column(ForeignKey("process_def.id"))
    code: Mapped[str] = mapped_column(String, nullable=False)
    display_name: Mapped[str] = mapped_column(String, nullable=False)
    spec_center: Mapped[float | None] = mapped_column(Float, nullable=True)
    spec_tolerance: Mapped[float | None] = mapped_column(Float, nullable=True)
    spec_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    spec_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    rule_type: Mapped[str] = mapped_column(String, default="plus_minus")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    excel_name_cell: Mapped[str | None] = mapped_column(String, nullable=True)
    excel_value_cell: Mapped[str | None] = mapped_column(String, nullable=True)
    excel_spec_cell: Mapped[str | None] = mapped_column(String, nullable=True)
    is_required: Mapped[bool] = mapped_column(Boolean, default=True)

    process: Mapped["ProcessDef"] = relationship(back_populates="measurement_items")


class Lot(Base):
    __tablename__ = "lot"
    __table_args__ = (UniqueConstraint("format_version_id", "lot_no"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    format_version_id: Mapped[str] = mapped_column(ForeignKey("format_version.id"))
    lot_no: Mapped[str] = mapped_column(String, nullable=False)
    product_code: Mapped[str | None] = mapped_column(String, nullable=True)
    instruction_no: Mapped[str | None] = mapped_column(String, nullable=True)
    customer_name: Mapped[str | None] = mapped_column(String, nullable=True)
    mat_no: Mapped[str | None] = mapped_column(String, nullable=True)
    process_slip_no: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    process_records: Mapped[list["ProcessRecord"]] = relationship(back_populates="lot")
    format_version: Mapped["FormatVersion"] = relationship()


class ProcessRecord(Base):
    __tablename__ = "process_record"
    __table_args__ = (UniqueConstraint("lot_id", "process_def_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lot_id: Mapped[int] = mapped_column(ForeignKey("lot.id"))
    process_def_id: Mapped[int] = mapped_column(ForeignKey("process_def.id"))
    status: Mapped[str] = mapped_column(String, default="draft")
    operator_name: Mapped[str | None] = mapped_column(String, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    lot: Mapped["Lot"] = relationship(back_populates="process_records")
    process: Mapped["ProcessDef"] = relationship()
    header_values: Mapped[list["HeaderValue"]] = relationship(back_populates="process_record", cascade="all, delete-orphan")
    measurement_values: Mapped[list["MeasurementValue"]] = relationship(
        back_populates="process_record", cascade="all, delete-orphan"
    )


class HeaderValue(Base):
    __tablename__ = "header_value"
    __table_args__ = (UniqueConstraint("process_record_id", "field_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    process_record_id: Mapped[int] = mapped_column(ForeignKey("process_record.id"))
    field_code: Mapped[str] = mapped_column(String, nullable=False)
    value_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    process_record: Mapped["ProcessRecord"] = relationship(back_populates="header_values")


class MeasurementValue(Base):
    __tablename__ = "measurement_value"
    __table_args__ = (UniqueConstraint("process_record_id", "measurement_item_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    process_record_id: Mapped[int] = mapped_column(ForeignKey("process_record.id"))
    measurement_item_id: Mapped[int] = mapped_column(ForeignKey("measurement_item.id"))
    measured_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    pass_fail: Mapped[str | None] = mapped_column(String, nullable=True)

    process_record: Mapped["ProcessRecord"] = relationship(back_populates="measurement_values")
    measurement_item: Mapped["MeasurementItem"] = relationship()


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lot_id: Mapped[int | None] = mapped_column(ForeignKey("lot.id"), nullable=True)
    action: Mapped[str] = mapped_column(String, nullable=False)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
