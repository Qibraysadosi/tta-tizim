"""Rows of the "enrolled" sheet and data exported from the state voucher system."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import ForeignKey, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, FileText, TimestampMixin, code_column
from app.models.dictionaries import Course, District
from app.models.enums import CitizenOrigin, NameLevel, VoucherStatus


class PersonNameMixin:
    """Raw and cleaned name columns shared by every table that stores a person."""

    raw_name: Mapped[str] = mapped_column(FileText(255), default="")
    full_name: Mapped[str] = mapped_column(FileText(255), default="")
    last_name: Mapped[str | None] = mapped_column(FileText(100))
    first_name: Mapped[str | None] = mapped_column(FileText(100))
    middle_name: Mapped[str | None] = mapped_column(FileText(100))
    name_key: Mapped[str] = mapped_column(FileText(255), default="", index=True)
    name_level: Mapped[NameLevel] = mapped_column(code_column(NameLevel), default=NameLevel.NONE)


class SheetEnrollment(PersonNameMixin, TimestampMixin, Base):
    """One row of the "Kursga yozilganlar" sheet."""

    __tablename__ = "sheet_enrollments"

    id: Mapped[int] = mapped_column(primary_key=True)
    row_key: Mapped[str] = mapped_column(String(64), unique=True)
    sheet_name: Mapped[str] = mapped_column(FileText(120), default="")
    row_number: Mapped[int] = mapped_column(default=0)
    raw_phone: Mapped[str] = mapped_column(FileText(255), default="")
    phones: Mapped[list[str]] = mapped_column(default=list)
    raw_course: Mapped[str | None] = mapped_column(FileText)
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id", ondelete="SET NULL"), index=True)
    extra_course_ids: Mapped[list[int]] = mapped_column(default=list)
    voucher_note: Mapped[str | None] = mapped_column(FileText)
    # False when the row is missing from the latest full upload of the sheet.
    is_active: Mapped[bool] = mapped_column(default=True, index=True)
    import_batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("import_batches.id", ondelete="SET NULL"), index=True
    )

    course: Mapped[Course | None] = relationship()


class VoucherGroup(TimestampMixin, Base):
    __tablename__ = "voucher_groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(120), unique=True)
    raw_direction: Mapped[str | None] = mapped_column(FileText)
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id", ondelete="SET NULL"), index=True)
    starts_on: Mapped[date | None]
    ends_on: Mapped[date | None]
    planned_hours: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal(120))
    held_hours: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal(0))
    import_batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("import_batches.id", ondelete="SET NULL"), index=True
    )

    course: Mapped[Course | None] = relationship()
    citizens: Mapped[list[VoucherCitizen]] = relationship(back_populates="group")


class VoucherCitizen(PersonNameMixin, TimestampMixin, Base):
    """A person in the state voucher system. Identity documents are never stored."""

    __tablename__ = "voucher_citizens"
    __table_args__ = (Index("ix_voucher_citizens_is_ours_status_code", "is_ours", "status_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    row_key: Mapped[str] = mapped_column(String(64), unique=True)
    origin: Mapped[CitizenOrigin] = mapped_column(code_column(CitizenOrigin), default=CitizenOrigin.VOUCHER)
    application_no: Mapped[str | None] = mapped_column(FileText(64), index=True)
    phones: Mapped[list[str]] = mapped_column(default=list)
    raw_district: Mapped[str | None] = mapped_column(FileText)
    district_id: Mapped[int | None] = mapped_column(
        ForeignKey("districts.id", ondelete="SET NULL"), index=True
    )
    institution: Mapped[str | None] = mapped_column(FileText)
    is_ours: Mapped[bool] = mapped_column(default=False)
    raw_direction: Mapped[str | None] = mapped_column(FileText)
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id", ondelete="SET NULL"), index=True)
    raw_status: Mapped[str | None] = mapped_column(FileText)
    status_code: Mapped[VoucherStatus | None] = mapped_column(code_column(VoucherStatus))
    added_on: Mapped[date | None] = mapped_column(index=True)
    voucher_on: Mapped[date | None]
    # False when the row is missing from the latest full upload of the voucher list.
    is_active: Mapped[bool] = mapped_column(default=True, index=True)
    group_id: Mapped[int | None] = mapped_column(
        ForeignKey("voucher_groups.id", ondelete="SET NULL"), index=True
    )
    import_batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("import_batches.id", ondelete="SET NULL"), index=True
    )

    district: Mapped[District | None] = relationship()
    course: Mapped[Course | None] = relationship()
    group: Mapped[VoucherGroup | None] = relationship(back_populates="citizens")


class Attendance(Base):
    """Hours one citizen attended on one day."""

    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint("citizen_id", "group_id", "day", postgresql_include=["hours"]),
        Index("ix_attendance_group_id_day", "group_id", "day"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    citizen_id: Mapped[int] = mapped_column(ForeignKey("voucher_citizens.id", ondelete="CASCADE"))
    group_id: Mapped[int] = mapped_column(ForeignKey("voucher_groups.id", ondelete="CASCADE"))
    day: Mapped[date]
    hours: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    import_batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("import_batches.id", ondelete="SET NULL"), index=True
    )

    citizen: Mapped[VoucherCitizen] = relationship()
    group: Mapped[VoucherGroup] = relationship()
