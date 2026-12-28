"""Leads of a period: how many, their statuses, answer times and the ones nobody has touched (TZ 4.7)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, fields, replace
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import (
    ColumnElement,
    Float,
    Label,
    Row,
    Select,
    SQLColumnExpression,
    and_,
    case,
    func,
    or_,
    select,
    true,
)
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.core.clock import local_day, utc_now
from app.db.functions import percentile
from app.models import ApiToken, ImportBatch, Lead, LeadEvent
from app.models.enums import ImportKind, ImportStatus, LeadStatus, TokenScope
from app.services.app_settings import AppSettings
from app.services.metrics.filters import (
    Filters,
    GroupBy,
    GroupKey,
    grouped,
    lead_conditions,
    nothing_arrived,
    share,
)
from app.services.worktime import neglect_cutoff, work_seconds

# The channel and its group are exported one after the other: within this time the two files count as one.
EXPORT_PAUSE = timedelta(hours=1)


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
    # Leads with at least one reaction or comment. None, here and below: the answers are not loaded yet.
    processed: int | None
    statuses: StatusCounts | None  # by the current status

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

    as_of: datetime  # the moment the numbers describe, see `Waiting`
    count: int | None  # None: all leads of the period are among the unknown ones
    leads: tuple[WaitingLead, ...]  # newest first, cut to the requested page
    unknown: int = 0  # look untouched, too, but the answers of their time are not loaded yet


@dataclass(frozen=True, slots=True)
class Reach:
    """How far the data go. Leads and answers come in files of their own, which end at different moments."""

    as_of: datetime  # the result of `data_as_of`
    work_until: datetime | None  # the answers are loaded up to here, at most `as_of`; None: there are none

    def knows(self, day: date) -> bool:
        """Whether the answers of this day are loaded, at least a part of them."""
        if self.work_until is None:
            return False
        return self.work_until == self.as_of or day <= local_day(self.work_until)

    def answered(self, days: Filters) -> Filters | None:
        """The part of these days whose answers are loaded, as it stood then; None: they are all later."""
        if self.work_until is None or not self.knows(days.first):
            return None
        ends_inside = self.work_until < self.as_of and local_day(self.work_until) <= days.last
        return replace(days, until=self.work_until) if ends_inside else days


@dataclass(frozen=True, slots=True)
class Waiting:
    """Which untouched leads have been waiting for too long. Every page and report asks here."""

    as_of: datetime  # waiting times are counted up to it: `Reach.work_until`
    neglected_until: datetime  # who arrived by then has been waiting for too long
    unknown_until: datetime  # who arrived after that, but by then, may have been: the answers are not loaded

    @classmethod
    def of(cls, reach: Reach | None, settings: AppSettings) -> Waiting | None:
        """None for an empty database, and as long as nothing is known about the work of the operators."""
        if reach is None or reach.work_until is None:
            return None
        hours, schedule = settings.leads.neglect_hours, settings.work
        neglected, unknown = (neglect_cutoff(m, hours, schedule) for m in (reach.work_until, reach.as_of))
        return cls(reach.work_until, neglected, unknown)

    def is_neglected(self) -> ColumnElement[bool]:
        return and_(Lead.events_count == 0, Lead.received_at <= self.neglected_until)

    def is_unknown(self) -> ColumnElement[bool]:
        is_late = and_(Lead.received_at > self.neglected_until, Lead.received_at <= self.unknown_until)
        return and_(Lead.events_count == 0, is_late)


def data_as_of(db: Session, now: datetime | None = None) -> datetime | None:
    """The latest moment the database knows about, but never later than now; None for an empty database.

    Data comes from manual exports: the time after the last one must not make leads look neglected
    (QARORLAR 24).
    """
    return _latest(_newest_lead(db), _newest_event(db), now)


def data_reach(db: Session, now: datetime | None = None) -> Reach | None:
    """The same together with the end of the answers; None for an empty database."""
    lead, event = _newest_lead(db), _newest_event(db)
    as_of = _latest(lead, event, now)
    if as_of is None:
        return None
    if event is None:
        return Reach(as_of, None)
    until = _work_until(db)
    return Reach(as_of, as_of if until is None or as_of - until <= EXPORT_PAUSE else until)


def _latest(lead: datetime | None, event: datetime | None, now: datetime | None) -> datetime | None:
    known = [moment for moment in (lead, event) if moment is not None]
    return min(now or utc_now(), max(known)) if known else None


def _newest_lead(db: Session) -> datetime | None:
    return db.scalar(select(func.max(Lead.received_at)))


def _newest_event(db: Session, *conditions: ColumnElement[bool]) -> datetime | None:
    last_day = select(func.max(LeadEvent.occurred_day)).where(*conditions).scalar_subquery()  # indexed
    in_it = LeadEvent.occurred_day == last_day
    return db.scalar(select(func.max(LeadEvent.occurred_at)).where(in_it, *conditions))


def _work_until(db: Session) -> datetime | None:
    """Up to which moment the answers are loaded; None: they come together with the leads.

    Reactions and comments are in the history of the discussion group. When only that of the channel is
    renewed, its new leads look as if nobody had called. An export of the group reaches up to its last
    message, which may be the copy of a lead: so a group that nobody has answered in since Friday is seen as
    such. A later event was sent by a bot: what it had not reported by its last call has not happened. The
    reactions in the channel itself do not count here. Their time is a guess, that of the post, and one of
    them says nothing about the answers that the other new leads have got in the group.
    """
    chats = select(ImportBatch.summary["chats"]).where(
        ImportBatch.kind == ImportKind.TELEGRAM, ImportBatch.status == ImportStatus.DONE
    )
    ends = [
        datetime.fromisoformat(chat["last_at"])
        for chats_of_batch in db.scalars(chats)
        for chat in chats_of_batch or ()
        if chat["last_at"] and not chat["type"].endswith("channel")
    ]
    tokens = db.execute(select(ApiToken.last_used_at, ApiToken.scopes)).tuples()
    calls = [at for at, scopes in tokens if at and TokenScope.INGEST_EVENTS in scopes]
    if not ends and not calls:
        return None
    newest = _newest_event(db, LeadEvent.time_estimated.is_(False))
    if newest is None or (ends and newest <= max(ends)):
        return max(ends, default=None)
    return max([newest, *calls])


def lead_counts(db: Session, filters: Filters) -> LeadCounts | None:
    """The main numbers of a period; None when nothing at all arrived in it."""
    row = db.execute(_count_query(filters)).one()
    if not row.leads and nothing_arrived(db, filters):
        return None
    return _lead_counts(row, has_answers(db, filters))


def breakdown(db: Session, filters: Filters, by: GroupBy) -> list[LeadGroup]:
    """The same numbers per group. Persons do not add up: one person can apply for two courses."""
    rows = db.execute(grouped(_count_query(filters), by)).all()
    is_known = has_answers(db, filters)
    return [LeadGroup(row.key, _lead_counts(row, is_known)) for row in rows]


def has_answers(db: Session, filters: Filters) -> bool:
    """False when no answer of the period can be loaded yet: "nobody has called" would be a guess. A reaction
    in the channel itself changes nothing: the others may have got theirs in the group.
    """
    reach = data_reach(db)
    return reach is not None and reach.answered(filters) is not None


def response_times(db: Session, filters: Filters) -> ResponseTimes:
    """How fast the leads of a period were answered."""
    return ResponseTimes.from_row(db.execute(response_query(lead_conditions(filters))).one())


def neglected_leads(
    db: Session,
    filters: Filters,
    settings: AppSettings,
    *,
    now: datetime | None = None,
    reach: Reach | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> Neglected | None:
    """Leads of the period that nobody has touched for too long; None when nothing arrived in the period, and
    as long as nothing is known about the work of the operators.

    `reach` is the result of `data_reach` for whoever has it already.
    """
    waiting = Waiting.of(reach or data_reach(db, now), settings)
    if waiting is None:
        return None
    is_neglected, is_unknown = waiting.is_neglected(), waiting.is_unknown()
    counters = (func.count().filter(is_neglected), func.count().filter(is_unknown))
    candidates = [*lead_conditions(filters), or_(is_neglected, is_unknown)]
    count, unknown = db.execute(select(*counters).select_from(Lead).where(*candidates)).tuples().one()
    if not count and not unknown and nothing_arrived(db, filters):
        return None
    is_judged = not unknown or filters.first <= local_day(waiting.neglected_until)
    if limit == 0:
        return Neglected(waiting.as_of, count if is_judged else None, (), unknown)
    page = (
        select(Lead.id, Lead.received_at)
        .where(*lead_conditions(filters), is_neglected)
        .order_by(Lead.received_at.desc(), Lead.id.desc())
        .limit(limit)
        .offset(offset)
    )
    leads = tuple(
        WaitingLead(lead_id, received_at, work_seconds(received_at, waiting.as_of, settings.work))
        for lead_id, received_at in db.execute(page)
    )
    return Neglected(waiting.as_of, count if is_judged else None, leads, unknown)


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

    def summary(name: str, seconds: InstrumentedAttribute[int | None]) -> list[Label[float]]:
        return [
            func.avg(seconds, type_=Float).label(f"{name}_average"),
            percentile(0.5, seconds).label(f"{name}_median"),
            percentile(0.9, seconds).label(f"{name}_p90"),
        ]

    return (
        select(
            *(column.label(name) for name, column in keys.items()),
            func.count().label("leads"),
            *summary("calendar", Lead.first_response_sec),
            *summary("working", Lead.first_response_work_sec),
        )
        .where(*conditions, Lead.first_response_sec.is_not(None))
        .group_by(*keys.values())
    )


def _count_query(filters: Filters) -> Select[Any]:
    person = func.coalesce(Lead.duplicate_of_id, Lead.id)
    processed: ColumnElement[bool] = Lead.events_count > 0
    status: SQLColumnExpression[LeadStatus | None] = Lead.current_status
    if filters.until is not None:
        # As it stood at that moment. Otherwise the leads of last week, whom the operators had a week more to
        # call, would make every morning look bad. What stood there before a later status is not known: it
        # counts as none.
        processed = and_(processed, func.coalesce(Lead.first_response_at <= filters.until, true()))
        status = case((Lead.current_status_at <= filters.until, Lead.current_status))
    return select(
        func.count().label("leads"),
        func.count(person.distinct()).label("persons"),
        func.count().filter(processed).label("processed"),
        *status_counters(status),
    ).where(*lead_conditions(filters))


def _lead_counts(row: Row[Any], is_known: bool) -> LeadCounts:
    if not is_known:
        return LeadCounts(row.leads, row.persons, None, None)
    return LeadCounts(row.leads, row.persons, row.processed, StatusCounts.from_row(row))
