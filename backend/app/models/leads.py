"""Leads, their phones and the history of operator actions."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, FileText, TimestampMixin, code_column
from app.models.dictionaries import Course, District, Source
from app.models.enums import EventKind, LeadStatus, NameLevel, ParseState
from app.models.people import Operator


class Lead(TimestampMixin, Base):
    """One lead card from the channel. Never deleted or merged; repeats point to the first lead."""

    __tablename__ = "leads"
    # Reports read a few short columns of all leads of a period. With these inside the index, PostgreSQL
    # need not open the rows, which are long because of the text of the card.
    __table_args__ = (
        Index(
            "ix_leads_received_day",
            "received_day",
            postgresql_include=[
                "id",
                "parse_state",
                "course_id",
                "district_id",
                "source_id",
                "current_status",
                "events_count",
                "duplicate_of_id",
                # For a period that is not over: what the other one looked like at the same time of day.
                "received_at",
                "first_response_at",
                "current_status_at",
            ],
        ),
        Index(
            "ix_leads_first_response_at",
            "first_response_at",
            postgresql_include=[
                "parse_state",
                "course_id",
                "district_id",
                "source_id",
                "responder_id",
                "first_response_sec",
                "first_response_work_sec",
            ],
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # "tg:<chat>:<message>" for Telegram, any stable id for the ingest API.
    external_id: Mapped[str] = mapped_column(String(120), unique=True)
    # The automatic copy of the channel post inside the discussion group.
    thread_external_id: Mapped[str | None] = mapped_column(String(120), unique=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))
    received_at: Mapped[datetime] = mapped_column(index=True)
    received_day: Mapped[date]  # Tashkent calendar day of `received_at`

    raw_text: Mapped[str] = mapped_column(FileText, default="")
    parse_state: Mapped[ParseState] = mapped_column(
        code_column(ParseState), default=ParseState.OK, index=True
    )
    parse_format: Mapped[str | None] = mapped_column(String(40))

    raw_name: Mapped[str] = mapped_column(FileText(255), default="")
    full_name: Mapped[str] = mapped_column(FileText(255), default="")
    last_name: Mapped[str | None] = mapped_column(FileText(100))
    first_name: Mapped[str | None] = mapped_column(FileText(100))
    middle_name: Mapped[str | None] = mapped_column(FileText(100))
    name_key: Mapped[str] = mapped_column(FileText(255), default="", index=True)
    name_level: Mapped[NameLevel] = mapped_column(code_column(NameLevel), default=NameLevel.NONE)

    age: Mapped[int | None]
    raw_district: Mapped[str | None] = mapped_column(FileText(255))
    district_id: Mapped[int | None] = mapped_column(
        ForeignKey("districts.id", ondelete="SET NULL"), index=True
    )
    raw_course: Mapped[str | None] = mapped_column(FileText(255))
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id", ondelete="SET NULL"), index=True)
    extra_course_ids: Mapped[list[int]] = mapped_column(default=list)

    # Derived from `events`; maintained by services/leads_state.py after every import or ingest call.
    current_status: Mapped[LeadStatus | None] = mapped_column(code_column(LeadStatus))
    current_status_at: Mapped[datetime | None]
    status_operator_id: Mapped[int | None] = mapped_column(ForeignKey("operators.id", ondelete="SET NULL"))
    first_response_at: Mapped[datetime | None]
    first_response_sec: Mapped[int | None]
    first_response_work_sec: Mapped[int | None]
    responder_id: Mapped[int | None] = mapped_column(
        ForeignKey("operators.id", ondelete="SET NULL"), index=True
    )
    events_count: Mapped[int] = mapped_column(default=0)
    comments_count: Mapped[int] = mapped_column(default=0)

    duplicate_of_id: Mapped[int | None] = mapped_column(
        ForeignKey("leads.id", ondelete="SET NULL"), index=True
    )
    import_batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("import_batches.id", ondelete="SET NULL"), index=True
    )

    source: Mapped[Source] = relationship()
    district: Mapped[District | None] = relationship()
    course: Mapped[Course | None] = relationship()
    responder: Mapped[Operator | None] = relationship(foreign_keys=[responder_id])
    status_operator: Mapped[Operator | None] = relationship(foreign_keys=[status_operator_id])
    phones: Mapped[list[LeadPhone]] = relationship(
        back_populates="lead", cascade="all, delete-orphan", order_by="LeadPhone.position"
    )
    events: Mapped[list[LeadEvent]] = relationship(
        back_populates="lead", cascade="all, delete-orphan", order_by="LeadEvent.occurred_at, LeadEvent.id"
    )


class LeadPhone(Base):
    __tablename__ = "lead_phones"
    __table_args__ = (UniqueConstraint("lead_id", "position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(default=0)
    e164: Mapped[str | None] = mapped_column(String(16), index=True)
    raw: Mapped[str] = mapped_column(FileText(120), default="")
    is_primary: Mapped[bool] = mapped_column(default=False)
    is_valid: Mapped[bool] = mapped_column(default=False)

    lead: Mapped[Lead] = relationship(back_populates="phones")


class LeadEvent(Base):
    """A reaction or a comment left by an operator under a lead."""

    __tablename__ = "lead_events"
    __table_args__ = (
        Index("ix_lead_events_lead_id_occurred_at", "lead_id", "occurred_at"),
        Index("ix_lead_events_operator_id_occurred_day", "operator_id", "occurred_day"),
        Index(  # everything the report about operators needs, see the indexes of `Lead`
            "ix_lead_events_occurred_day",
            "occurred_day",
            postgresql_include=[
                "lead_id",
                "operator_id",
                "kind",
                "status_code",
                "occurred_at",
                "time_estimated",
                "removed_at",
            ],
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    external_id: Mapped[str] = mapped_column(String(160), unique=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"))
    kind: Mapped[EventKind] = mapped_column(code_column(EventKind))
    occurred_at: Mapped[datetime]
    occurred_day: Mapped[date]
    # Exports may omit when a reaction was set; estimated times are never used for response-time metrics.
    time_estimated: Mapped[bool] = mapped_column(default=False)
    status_code: Mapped[LeadStatus | None] = mapped_column(code_column(LeadStatus), index=True)
    emoji: Mapped[str | None] = mapped_column(FileText(32))
    text: Mapped[str | None] = mapped_column(FileText)
    operator_id: Mapped[int | None] = mapped_column(ForeignKey("operators.id", ondelete="SET NULL"))
    # True when the operator was inferred from the nearest comment, not stated by the source.
    operator_inferred: Mapped[bool] = mapped_column(default=False)
    raw_actor: Mapped[str | None] = mapped_column(FileText(160))
    raw_actor_id: Mapped[str | None] = mapped_column(String(64), index=True)
    # Set when a later snapshot no longer contains the reaction; kept for history, ignored for the status.
    removed_at: Mapped[datetime | None]
    import_batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("import_batches.id", ondelete="SET NULL"), index=True
    )

    lead: Mapped[Lead] = relationship(back_populates="events")
    operator: Mapped[Operator | None] = relationship()
