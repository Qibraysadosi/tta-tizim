"""What the call-centre operators did in a period (TZ 4.7).

Unlike all other indicators these follow the day of the work, not the day the lead arrived, and the result of
an operator is the status this operator has set, not the current status of the lead (QARORLAR 20).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import ColumnElement, Row, Select, Subquery, and_, case, func, literal, or_, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.models import Lead, LeadEvent
from app.models.enums import EventKind, KpiDimension, LeadStatus
from app.services.app_settings import AppSettings
from app.services.metrics.filters import (
    Filters,
    answer_conditions,
    event_conditions,
    nothing_done,
    precomputed,
)
from app.services.metrics.leads import (
    Durations,
    ResponseTimes,
    StatusCounts,
    response_query,
    status_counters,
)

NO_ANSWERS = ResponseTimes(0, Durations(), Durations())


@dataclass(frozen=True, slots=True)
class Work:
    """Work of one operator, or of several operators together."""

    handled: int  # different leads with at least one reaction or comment
    statuses: StatusCounts  # how the work on these leads ended; without a status reaction: `no_status`
    comments: int
    response: ResponseTimes  # leads this operator was the first to answer, by the day of that answer


@dataclass(frozen=True, slots=True)
class OperatorWork:
    operator_id: int | None  # None: the source does not tell who it was
    work: Work


@dataclass(frozen=True, slots=True)
class OperatorTable:
    rows: tuple[OperatorWork, ...]  # operators who did something: most leads first, the unknown one last
    total: Work | None  # a lead of two operators counts once; None: nobody did anything in the period


@dataclass(frozen=True, slots=True)
class WorkDay:
    """One day of a chart. A lead handled on two days counts on both: days do not add up to a period."""

    day: date
    handled: int
    statuses: StatusCounts


def operator_table(db: Session, filters: Filters, settings: AppSettings) -> OperatorTable:
    """One row per operator and the total; with an operator in the filters only this operator's row."""
    done, answered = event_conditions(filters), answer_conditions(filters)
    times = {
        row.operator_id: ResponseTimes.from_row(row)
        for row in db.execute(response_query(answered, operator_id=Lead.responder_id))
    }
    rows = [
        OperatorWork(row.operator_id, _work(row, times.get(row.operator_id, NO_ANSWERS)))
        for row in db.execute(_work_query(done, settings, operator_id=LeadEvent.operator_id))
    ]
    if not rows and nothing_done(db, filters):
        return OperatorTable((), None)
    rows.sort(key=lambda row: (row.operator_id is None, -row.work.handled, row.operator_id))
    all_times = ResponseTimes.from_row(db.execute(response_query(answered)).one())
    return OperatorTable(tuple(rows), _work(db.execute(_work_query(done, settings)).one(), all_times))


def operator_days(db: Session, filters: Filters, settings: AppSettings) -> list[WorkDay]:
    """Every day of the period for the chosen operators together; empty when nobody did anything in it.

    One operator without other filters is read from `kpi_daily`.
    """
    query = precomputed(filters, {KpiDimension.OPERATOR})
    if query is None:
        query = _work_query(event_conditions(filters), settings, day=LeadEvent.occurred_day)
    days = {row.day: WorkDay(row.day, row.leads, StatusCounts.from_row(row)) for row in db.execute(query)}
    if not days and nothing_done(db, filters):
        return []
    return [days.get(day) or WorkDay(day, 0, StatusCounts()) for day in filters.each_day()]


def work_pairs(
    conditions: Iterable[ColumnElement[bool]], settings: AppSettings, **keys: InstrumentedAttribute[Any]
) -> Subquery:
    """One row per lead and value of the given columns (operator, day): how the work ended, and its comments.

    The conditions are about `LeadEvent` alone. The status is chosen like the current status of a lead
    (services/leads_state.py): the latest reaction that still stands; if the time of one of them is only a
    guess, the order of statuses in the settings decides.
    """
    stands = and_(
        LeadEvent.kind == EventKind.REACTION,
        LeadEvent.status_code.is_not(None),
        LeadEvent.removed_at.is_(None),
    )
    # Without OFFSET 0 PostgreSQL would merge the two queries and work `stands` out again for every status.
    events = (
        select(
            *(column.label(name) for name, column in keys.items()),
            LeadEvent.lead_id,
            case((stands, LeadEvent.status_code)).label("status"),
            case((stands, LeadEvent.occurred_at)).label("set_at"),
            and_(stands, LeadEvent.time_estimated).label("is_guess"),
            (LeadEvent.kind == EventKind.COMMENT).label("is_comment"),
        )
        .where(*conditions)
        .offset(0)
        .subquery()
        .c
    )
    latest = func.max(events.set_at)
    has_guess = func.count().filter(events.is_guess) > 0

    def decides(status: LeadStatus) -> ColumnElement[bool]:
        own = func.max(events.set_at).filter(events.status == status)
        return or_(own == latest, and_(own.is_not(None), has_guess))

    status = case(
        *((decides(code), literal(code, LeadEvent.status_code.type)) for code in settings.status_map.priority)
    )
    groups = [events[name] for name in keys]
    return (
        select(
            *groups,
            events.lead_id,
            status.label("status"),
            func.count().filter(events.is_comment).label("comments"),
        )
        .group_by(*groups, events.lead_id)
        .subquery()
    )


def _work_query(
    conditions: Iterable[ColumnElement[bool]], settings: AppSettings, **keys: InstrumentedAttribute[Any]
) -> Select[Any]:
    """Columns are named like those of `kpi_daily`: `leads` are the handled ones."""
    pairs = work_pairs(conditions, settings, **keys).c
    names = [pairs[name] for name in keys]
    leads, comments = func.count().label("leads"), func.sum(pairs.comments).label("comments")
    return select(*names, leads, *status_counters(pairs.status), comments).group_by(*names)


def _work(row: Row[Any], response: ResponseTimes) -> Work:
    return Work(row.leads, StatusCounts.from_row(row), int(row.comments or 0), response)
