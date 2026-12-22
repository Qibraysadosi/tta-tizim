"""Leads of a period: how many, their statuses, answer times and the ones nobody has touched (TZ 4.7)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, fields
from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, Float, Label, Row, Select, SQLColumnExpression, func, literal, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.core.clock import utc_now
from app.models import Lead, LeadEvent
from app.models.enums import LeadStatus
from app.services.app_settings import AppSettings
from app.services.metrics.filters import (
    GROUP_COLUMNS,
    Filters,
    GroupBy,
    GroupKey,
    lead_conditions,
    nothing_arrived,
    share,
)
from app.services.worktime import neglect_cutoff, work_seconds


@dataclass(frozen=True, slots=True)
class StatusCounts:
    """Leads by status; the six numbers together are all leads that were counted."""

    kotarmadi: int = 0
    keladi: int = 0
    rad_etdi: int = 0
    raqam_yoq: int = 0
    oylayapti: int = 0
    no_status: int = 0

    @classmethod
    def from_row(cls, row: Row[Any]) -> StatusCounts:
        """From a row of a query with the columns of `status_counters`."""
        return cls(*(getattr(row, field.name) for field in fields(cls)))


@dataclass(frozen=True, slots=True)
class LeadCounts:
    leads: int
    persons: int  # different people: repeated applications of one person count once
    processed: int  # leads with at least one reaction or comment
    statuses: StatusCounts  # by the current status

    @property
    def processed_share(self) -> float | None:
        return share(self.processed, self.leads)


@dataclass(frozen=True, slots=True)
class LeadGroup:
    """Leads that share one course, district, source, status or day."""

    key: GroupKey
    counts: LeadCounts


@dataclass(frozen=True, slots=True)
class Durations:
    """Summary of durations in seconds; None when there are none."""

    average: float | None = None
    median: float | None = None
    p90: float | None = None  # nine out of ten are not longer


@dataclass(frozen=True, slots=True)
class ResponseTimes:
    """Time from the arrival of a lead to the first reaction or comment."""

    leads: int  # leads with a known answer time; only they are in the numbers below
    calendar: Durations  # nights and days off included
    working: Durations  # only the hours of the `work` setting

    @classmethod
    def from_row(cls, row: Row[Any]) -> ResponseTimes:
        """From a row of `response_query`."""
        return cls(
            row.leads,
            Durations(row.calendar_average, row.calendar_median, row.calendar_p90),
            Durations(row.working_average, row.working_median, row.working_p90),
        )


@dataclass(frozen=True, slots=True)
class WaitingLead:
    lead_id: int
    received_at: datetime
    waiting_sec: int  # working time that has passed since the lead arrived


@dataclass(frozen=True, slots=True)
class Neglected:
    """Leads without any reaction or comment for longer than the `leads.neglect_hours` setting."""

    as_of: datetime  # the moment the numbers describe, see `data_as_of`
    count: int
    leads: tuple[WaitingLead, ...]  # newest first, cut to the requested page


def data_as_of(db: Session, now: datetime | None = None) -> datetime | None:
    """The latest moment the database knows about, but never later than now; None for an empty database.

    Data comes from manual exports: the time after the last one must not make leads look neglected
    (QARORLAR 24).
    """
    last_day = select(func.max(LeadEvent.occurred_day)).scalar_subquery()  # indexed, unlike the exact time
    latest = (
        db.scalar(select(func.max(Lead.received_at))),
        db.scalar(select(func.max(LeadEvent.occurred_at)).where(LeadEvent.occurred_day == last_day)),
    )
    known = [moment for moment in latest if moment is not None]
    return min(now or utc_now(), max(known)) if known else None


def lead_counts(db: Session, filters: Filters) -> LeadCounts | None:
    """The main numbers of a period; None when nothing at all arrived in it."""
    counts = _lead_counts(db.execute(select(*lead_counters()).where(*lead_conditions(filters))).one())
    return counts if counts.leads or not nothing_arrived(db, filters) else None


def breakdown(db: Session, filters: Filters, by: GroupBy) -> list[LeadGroup]:
    """The same numbers per course, district, source, status (largest group first) or day (in order).

    Groups without leads are not listed. Persons do not add up: one can apply for two courses.
    """
    key = GROUP_COLUMNS[by]
    order = [key] if by == GroupBy.DAY else [func.count().desc(), key.nulls_last()]
    query = (
        select(key.label("key"), *lead_counters())
        .where(*lead_conditions(filters))
        .group_by(key)
        .order_by(*order)
    )
    return [LeadGroup(row.key, _lead_counts(row)) for row in db.execute(query)]


def response_times(db: Session, filters: Filters) -> ResponseTimes:
    """How fast the leads of a period were answered."""
    return ResponseTimes.from_row(db.execute(response_query(lead_conditions(filters))).one())


def neglected_leads(
    db: Session,
    filters: Filters,
    settings: AppSettings,
    *,
    now: datetime | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> Neglected | None:
    """Leads of the period that nobody has touched for too long; None when nothing arrived in the period."""
    as_of = data_as_of(db, now)
    if as_of is None or nothing_arrived(db, filters):
        return None
    cutoff = neglect_cutoff(as_of, settings.leads.neglect_hours, settings.work)
    conditions = [*lead_conditions(filters), Lead.events_count == 0, Lead.received_at <= cutoff]
    count = db.scalar(select(func.count()).select_from(Lead).where(*conditions)) or 0
    page = (
        select(Lead.id, Lead.received_at)
        .where(*conditions)
        .order_by(Lead.received_at.desc(), Lead.id.desc())
        .limit(limit)
        .offset(offset)
    )
    leads = tuple(
        WaitingLead(lead_id, received_at, work_seconds(received_at, as_of, settings.work))
        for lead_id, received_at in db.execute(page)
    )
    return Neglected(as_of, count, leads)


def lead_counters() -> list[Label[int]]:
    """Columns of a (grouped) query over `Lead`, named like the fields of `LeadCounts` and `StatusCounts`."""
    person = func.coalesce(Lead.duplicate_of_id, Lead.id)
    return [
        func.count().label("leads"),
        func.count(person.distinct()).label("persons"),
        func.count().filter(Lead.events_count > 0).label("processed"),
        *status_counters(Lead.current_status),
    ]


def status_counters(status: SQLColumnExpression[LeadStatus | None]) -> list[Label[int]]:
    """Columns that count rows by status, for `StatusCounts.from_row`."""
    return [
        *(func.count().filter(status == code).label(code.value) for code in LeadStatus),
        func.count().filter(status.is_(None)).label("no_status"),
    ]


def response_query(
    conditions: Iterable[ColumnElement[bool]], **keys: InstrumentedAttribute[Any]
) -> Select[Any]:
    """Answer times of the leads that meet the conditions, for `ResponseTimes.from_row`.

    One row, or one per value of the given columns: `operator_id=Lead.responder_id` adds such a column.
    """
    groups = list(keys.values())

    def ranked(seconds: InstrumentedAttribute[int | None], name: str) -> list[Label[int]]:
        position = func.row_number().over(partition_by=groups, order_by=seconds) - 1
        return [seconds.label(name), position.label(f"{name}_position")]

    known = (
        select(
            *(column.label(name) for name, column in keys.items()),
            (func.count().over(partition_by=groups) - 1).label("last"),
            *ranked(Lead.first_response_sec, "calendar"),
            *ranked(Lead.first_response_work_sec, "working"),
        )
        .where(*conditions, Lead.first_response_sec.is_not(None))
        .subquery()
        .c
    )

    def summary(name: str) -> list[Label[float]]:
        seconds, position = known[name], known[f"{name}_position"]
        return [
            func.avg(seconds, type_=Float).label(f"{name}_average"),
            _percentile(0.5, seconds, position, known.last).label(f"{name}_median"),
            _percentile(0.9, seconds, position, known.last).label(f"{name}_p90"),
        ]

    names = [known[name] for name in keys]
    leads = func.count().label("leads")
    return select(*names, leads, *summary("calendar"), *summary("working")).group_by(*names)


def _percentile(
    fraction: float, value: ColumnElement[Any], position: ColumnElement[int], last: ColumnElement[int]
) -> ColumnElement[float]:
    """Interpolated between the two nearest values, exactly like percentile_cont, which SQLite does not have.

    `position` is the place of a value in the sorted list, from 0 to `last`. The wanted place lies between two
    values, and the closer one of them is, the more it weighs. All others are at least one step away.
    """
    weight = 1 - func.abs(position - literal(fraction) * last)
    return func.sum(value * weight).filter(weight > 0)


def _lead_counts(row: Row[Any]) -> LeadCounts:
    return LeadCounts(row.leads, row.persons, row.processed, StatusCounts.from_row(row))
