"""Leads day by day for the charts, and the precomputed counters behind them (`kpi_daily`; TZ 4.7, 4.14)."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import (
    ColumnElement,
    Label,
    Row,
    Select,
    SQLColumnExpression,
    delete,
    func,
    insert,
    literal,
    select,
    true,
)
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.models import KpiDaily, Lead, LeadEvent
from app.models.enums import KpiDimension, LeadStatus
from app.services.app_settings import AppSettings
from app.services.metrics.coverage import FINISHED, IN_VOUCHER, STUDYING, has_voucher_data, with_voucher
from app.services.metrics.filters import (
    COUNTED_EVENT,
    ON_A_LEAD,
    RECOGNIZED,
    UNKNOWN,
    Filters,
    lead_conditions,
    nothing_arrived,
    precomputed,
    share,
)
from app.services.metrics.leads import Reach, StatusCounts, data_reach, status_counters
from app.services.metrics.operators import work_pairs

# In each of these dimensions every lead is counted once, on the day it arrived.
LEAD_KEYS: dict[KpiDimension, ColumnElement[int]] = {
    KpiDimension.ALL: literal(UNKNOWN),
    KpiDimension.COURSE: func.coalesce(Lead.course_id, UNKNOWN),
    KpiDimension.DISTRICT: func.coalesce(Lead.district_id, UNKNOWN),
    KpiDimension.SOURCE: func.coalesce(Lead.source_id, UNKNOWN),
}


@dataclass(frozen=True, slots=True)
class DailyPoint:
    """Leads that arrived on one day."""

    day: date
    leads: int
    first_time: int  # first applications, without people who had already applied before
    processed: int | None  # with a reaction or a comment, on whatever day; None: the answers are not loaded
    statuses: StatusCounts | None  # by the current status; None together with `processed`
    in_voucher: int | None  # None, here and below: no voucher list was imported yet
    studying: int | None
    finished: int | None

    @property
    def processed_share(self) -> float | None:
        return share(self.processed, self.leads)


def daily_series(db: Session, filters: Filters, *, reach: Reach | None = None) -> list[DailyPoint]:
    """Every day of the period, days without leads included; empty when nothing arrived in the period.

    With at most one course, district or source the numbers come from `kpi_daily`. An operator filter selects
    the leads this operator has worked on, still by the day they arrived; the work itself, by the day it was
    done, is in `operators.operator_days`. `reach` is the result of `data_reach` for whoever has it already.
    """
    query = precomputed(filters, LEAD_KEYS)
    if query is None:
        query = _lead_query(Lead.received_day.label("day")).where(*lead_conditions(filters))
        query = query.group_by(Lead.received_day)
    rows = db.execute(query).all()
    if not rows and nothing_arrived(db, filters):
        return []
    reach, has_vouchers = reach or data_reach(db), has_voucher_data(db)
    known = {day: reach is not None and reach.knows(day) for day in filters.each_day()}
    points = {row.day: _point(row, known[row.day], has_vouchers) for row in rows}
    nobody = 0 if has_vouchers else None

    def nothing(day: date) -> DailyPoint:
        processed, statuses = (0, StatusCounts()) if known[day] else (None, None)
        return DailyPoint(day, 0, 0, processed, statuses, nobody, nobody, nobody)

    return [points.get(day) or nothing(day) for day in known]


def rebuild_daily(db: Session, settings: AppSettings, days: Collection[date] | None = None) -> int:
    """Count the given days anew, or all days when None; returns the number of rows (the caller commits).

    A change concerns the day a lead arrived and the days of its events, both the old and the new ones when a
    day itself has changed. Changes of matches, settings or operators concern all days.
    """

    def chosen(day: InstrumentedAttribute[date]) -> ColumnElement[bool]:
        return true() if days is None else day.in_(days)

    db.execute(delete(KpiDaily).where(chosen(KpiDaily.day)))
    day = Lead.received_day
    for dimension, key in LEAD_KEYS.items():
        query = _lead_query(day.label("day"), _dimension(dimension), key.label("key"))
        _store(db, query.where(RECOGNIZED, chosen(day)).group_by(day, key))
    _store(db, _operator_query([COUNTED_EVENT, ON_A_LEAD, chosen(LeadEvent.occurred_day)], settings))
    return db.scalar(select(func.count()).select_from(KpiDaily).where(chosen(KpiDaily.day))) or 0


def _store(db: Session, query: Select[Any]) -> None:
    db.execute(insert(KpiDaily).from_select(query.selected_columns.keys(), query))


def _dimension(dimension: KpiDimension) -> Label[KpiDimension]:
    return literal(dimension, KpiDaily.dimension.type).label("dimension")


def _lead_query(*keys: Label[Any]) -> Select[Any]:
    return with_voucher(
        select(*keys, *_counters(Lead.events_count > 0, Lead.current_status)).select_from(Lead)
    )


def _operator_query(conditions: list[ColumnElement[bool]], settings: AppSettings) -> Select[Any]:
    """The leads an operator has handled on a day, with the status this operator has set on that day."""
    work = work_pairs(conditions, settings, day=LeadEvent.occurred_day, operator_id=LeadEvent.operator_id)
    key = func.coalesce(work.c.operator_id, UNKNOWN)
    keys = [work.c.day, _dimension(KpiDimension.OPERATOR), key.label("key")]
    query = select(*keys, *_counters(true(), work.c.status)).join_from(work, Lead, Lead.id == work.c.lead_id)
    return with_voucher(query).group_by(work.c.day, key)


def _counters(
    processed: ColumnElement[bool], status: SQLColumnExpression[LeadStatus | None]
) -> list[Label[int]]:
    """The counters of `kpi_daily` under their own names, for a query over `Lead` with its voucher data."""
    return [
        func.count().label("leads"),
        func.count().filter(Lead.duplicate_of_id.is_(None)).label("first_time"),
        func.count().filter(processed).label("processed"),
        *status_counters(status),
        func.count().filter(IN_VOUCHER).label("in_voucher"),
        func.count().filter(STUDYING).label("studying"),
        func.count().filter(FINISHED).label("finished"),
    ]


def _point(row: Row[Any], has_work: bool, has_vouchers: bool) -> DailyPoint:
    work = (row.processed, StatusCounts.from_row(row)) if has_work else (None, None)
    vouchers = (row.in_voucher, row.studying, row.finished) if has_vouchers else (None, None, None)
    return DailyPoint(row.day, row.leads, row.first_time, *work, *vouchers)
