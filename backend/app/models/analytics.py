"""Computed results: matches, ad spend and precomputed daily indicators."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, FileText, JsonType, TimestampMixin, code_column
from app.models.dictionaries import Course
from app.models.enums import KpiDimension, MatchRule
from app.models.leads import Lead
from app.models.vouchers import SheetEnrollment, VoucherCitizen


class Match(Base):
    """Is this lead (or sheet row) present in the voucher system? One row per lead / sheet row."""

    __tablename__ = "matches"
    __table_args__ = (
        CheckConstraint("(lead_id IS NULL) <> (sheet_enrollment_id IS NULL)", name="one_subject"),
        # Reports join the result to all leads of a period and need nothing but these columns.
        UniqueConstraint("lead_id", postgresql_include=["is_found", "citizen_id", "rule", "flags"]),
        Index("ix_matches_is_found_rule", "is_found", "rule"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int | None] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"))
    sheet_enrollment_id: Mapped[int | None] = mapped_column(
        ForeignKey("sheet_enrollments.id", ondelete="CASCADE"), unique=True
    )
    citizen_id: Mapped[int | None] = mapped_column(
        ForeignKey("voucher_citizens.id", ondelete="SET NULL"), index=True
    )
    is_found: Mapped[bool] = mapped_column(default=False)
    rule: Mapped[MatchRule | None] = mapped_column(code_column(MatchRule, 10))
    confidence: Mapped[float | None]
    flags: Mapped[list[str]] = mapped_column(default=list)
    detail: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    rules_version: Mapped[str] = mapped_column(String(64))
    computed_at: Mapped[datetime]

    lead: Mapped[Lead | None] = relationship()
    sheet_enrollment: Mapped[SheetEnrollment | None] = relationship()
    citizen: Mapped[VoucherCitizen | None] = relationship()


class AdSpend(TimestampMixin, Base):
    """One row of the advertising report: spend of one ad on one day."""

    __tablename__ = "ad_spend"
    __table_args__ = (Index("ix_ad_spend_day_campaign", "day", "campaign"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    row_key: Mapped[str] = mapped_column(String(64), unique=True)
    day: Mapped[date]
    campaign: Mapped[str] = mapped_column(FileText)
    ad_set: Mapped[str | None] = mapped_column(FileText)
    ad: Mapped[str | None] = mapped_column(FileText)
    spend: Mapped[Decimal] = mapped_column(Numeric(16, 2))
    currency: Mapped[str] = mapped_column(String(8), default="")
    # None when the report has no such column: unknown is not the same as zero.
    impressions: Mapped[int | None]
    clicks: Mapped[int | None]
    reported_leads: Mapped[int | None]
    # Recognised from the campaign or ad-set name; lets spend follow the course filter.
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id", ondelete="SET NULL"), index=True)
    import_batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("import_batches.id", ondelete="SET NULL"), index=True
    )

    course: Mapped[Course | None] = relationship()


class KpiDaily(Base):
    """Additive counters per Tashkent day and one dimension value; `key` is 0 for "all" and for "unknown"."""

    __tablename__ = "kpi_daily"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    dimension: Mapped[KpiDimension] = mapped_column(code_column(KpiDimension), primary_key=True)
    key: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    leads: Mapped[int] = mapped_column(default=0)
    first_time: Mapped[int] = mapped_column(default=0)
    processed: Mapped[int] = mapped_column(default=0)
    kotarmadi: Mapped[int] = mapped_column(default=0)
    keladi: Mapped[int] = mapped_column(default=0)
    rad_etdi: Mapped[int] = mapped_column(default=0)
    raqam_yoq: Mapped[int] = mapped_column(default=0)
    oylayapti: Mapped[int] = mapped_column(default=0)
    no_status: Mapped[int] = mapped_column(default=0)
    in_voucher: Mapped[int] = mapped_column(default=0)
    studying: Mapped[int] = mapped_column(default=0)
    finished: Mapped[int] = mapped_column(default=0)
