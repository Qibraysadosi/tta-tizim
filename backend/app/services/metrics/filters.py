"""Common ground of all indicators: which leads and events a report covers, what "undefined" means (TZ 4.7).

A lead belongs to a period by the Tashkent day it arrived, an operator's work by the day it was done
(QARORLAR 20). Several values inside one filter mean "any of them"; different filters must all fit.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from enum import StrEnum
from typing import Any, NamedTuple

from sqlalchemy import ColumnElement, Select, and_, exists, func, not_, or_, select
from sqlalchemy.orm import InstrumentedAttribute, Session, aliased

from app.core.clock import day_bounds, local_day
from app.models import KpiDaily, Lead, LeadEvent, Operator
from app.models.enums import KpiDimension, LeadStatus, ParseState

UNKNOWN = 0  # filter value for "course or district not recognised" and for "operator not known"
MAX_DAYS = 3660  # ten years; every chart gets one point per day, so an endless period must be refused


class Gap(NamedTuple):
    """Days inside a period, both included."""

    first_day: date
    last_day: date


@dataclass(frozen=True, slots=True)
class Filters:
    """What a report covers: the days `first`..`last`, both included, and lists of ids (empty = no filter)."""

    first: date
    last: date
    course_ids: tuple[int, ...] = ()  # by the primary course of the lead
    district_ids: tuple[int, ...] = ()
    source_ids: tuple[int, ...] = ()
    operator_ids: tuple[int, ...] = ()
    # Leads and work as they stood at this moment, see `shifted`. None: the whole of the last day.
    until: datetime | None = None
    # Leads of these days are left out, for example because no advert report tells what they have cost.
    gaps: tuple[Gap, ...] = ()

    def __post_init__(self) -> None:
        if self.last < self.first:
            raise ValueError("period ends before it starts")
        if self.days > MAX_DAYS:
            raise ValueError(f"period is longer than {MAX_DAYS} days")
        for name in ("course_ids", "district_ids", "source_ids", "operator_ids"):
            ids = getattr(self, name)
            if any(i < UNKNOWN for i in ids):
                raise ValueError(f"{name} contains a negative id")
            object.__setattr__(self, name, tuple(sorted(set(ids))))
        if UNKNOWN in self.source_ids:
            raise ValueError("the source of a lead is always known")

    @property
    def days(self) -> int:
        return (self.last - self.first).days + 1

    def each_day(self) -> list[date]:
        """Without those in the `gaps`."""
        days = (self.first + timedelta(days=offset) for offset in range(self.days))
        return [day for day in days if not any(gap.first_day <= day <= gap.last_day for gap in self.gaps)]

    def previous(self, as_of: datetime | None = None) -> Filters:
        """The period to compare with: of equal length, with the same filters, directly before this one.

        Less than a week is compared with the same days of the week before. A Monday and a Tuesday would look
        far too good or far too bad beside a weekend (QARORLAR 57). For `as_of` see `shifted`.
        """
        return self.shifted(-max(self.days, 7), as_of)

    def shifted(self, days: int, as_of: datetime | None = None) -> Filters:
        """The same period that many days later, or earlier when the number is negative.

        `as_of` is the moment of the data (`leads.data_as_of`). When it lies in this period, the period is not
        over yet, and the other one stops at the same time of the same day: every morning would look like a
        collapse beside the whole of yesterday.
        """
        shift = timedelta(days=days)
        is_open = as_of is not None and self.first <= local_day(as_of) <= self.last
        until = as_of + shift if as_of is not None and is_open else None
        return replace(self, first=self.first + shift, last=self.last + shift, until=until)


class GroupBy(StrEnum):
    """What leads can be split by, see `grouped`."""

    COURSE = "course"
    DISTRICT = "district"
    SOURCE = "source"
    STATUS = "status"
    DAY = "day"


# Value that the leads of one group share: an id, a status or a day. None: not recognised, without a status.
GroupKey = int | LeadStatus | date | None

GROUP_COLUMNS: dict[GroupBy, InstrumentedAttribute[Any]] = {
    GroupBy.COURSE: Lead.course_id,
    GroupBy.DISTRICT: Lead.district_id,
    GroupBy.SOURCE: Lead.source_id,
    GroupBy.STATUS: Lead.current_status,
    GroupBy.DAY: Lead.received_day,
}

# Cards the parser did not understand may be adverts: they are no leads (QARORLAR 19).
RECOGNIZED: ColumnElement[bool] = Lead.parse_state != ParseState.UNRECOGNIZED

# What people and bots marked "not in reports" do never counts (QARORLAR 23). An unknown operator does count.
COUNTED_EVENT: ColumnElement[bool] = or_(
    LeadEvent.operator_id.is_(None),
    LeadEvent.operator_id.not_in(select(Operator.id).where(Operator.counts_in_reports.is_(False))),
)

# Neither does work on unrecognised cards. They are few: looking for them is faster than joining all leads.
_unread = aliased(Lead)
ON_A_LEAD: ColumnElement[bool] = ~exists().where(
    _unread.id == LeadEvent.lead_id, _unread.parse_state == ParseState.UNRECOGNIZED
)


def lead_conditions(filters: Filters, *, with_unrecognized: bool = False) -> list[ColumnElement[bool]]:
    """Conditions on `Lead` that select the leads of a report.

    `with_unrecognized` is for the data-quality indicators, which look at every card of the channel.
    """
    conditions = [Lead.received_day.between(filters.first, filters.last), *_traits(filters)]
    if filters.until is not None:
        conditions.append(Lead.received_at <= filters.until)
    conditions += [not_(Lead.received_day.between(*gap)) for gap in filters.gaps]
    if not with_unrecognized:
        conditions.append(RECOGNIZED)
    if filters.operator_ids:
        worked_on = select(LeadEvent.lead_id).where(_operators(filters), COUNTED_EVENT)
        if filters.until is not None:  # a time that is not known counts as earlier, as for the first answer
            is_done = or_(LeadEvent.time_estimated, LeadEvent.occurred_at <= filters.until)
            worked_on = worked_on.where(is_done)
        conditions.append(Lead.id.in_(worked_on))
    return conditions


def event_conditions(filters: Filters) -> list[ColumnElement[bool]]:
    """Conditions on `LeadEvent` that select the work done in the period."""
    in_period = LeadEvent.occurred_day.between(filters.first, filters.last)
    conditions = [in_period, COUNTED_EVENT, ON_A_LEAD]
    if filters.until is not None:
        conditions.append(LeadEvent.occurred_at <= filters.until)
    if traits := _traits(filters):
        conditions.append(LeadEvent.lead_id.in_(select(Lead.id).where(*traits)))
    if filters.operator_ids:
        conditions.append(_operators(filters))
    return conditions


def answer_conditions(filters: Filters) -> list[ColumnElement[bool]]:
    """Conditions on `Lead` that select the leads whose first answer was given in the period."""
    start, end = day_bounds(filters.first, filters.last)
    in_period = and_(Lead.first_response_at >= start, Lead.first_response_at < end)
    conditions = [in_period, RECOGNIZED, *_traits(filters)]
    if filters.until is not None:
        conditions.append(Lead.first_response_at <= filters.until)
    if filters.operator_ids:
        conditions.append(_one_of(Lead.responder_id, filters.operator_ids))
    return conditions


def precomputed(filters: Filters, dimensions: Collection[KpiDimension]) -> Select[Any] | None:
    """Rows of `kpi_daily` that hold the answer, or None when it has to be counted.

    They hold it for a single value of one of the given dimensions, and for all leads together, but only by
    whole days.
    """
    if filters.until is not None or filters.gaps:
        return None
    chosen = [
        *((KpiDimension.COURSE, i) for i in filters.course_ids),
        *((KpiDimension.DISTRICT, i) for i in filters.district_ids),
        *((KpiDimension.SOURCE, i) for i in filters.source_ids),
        *((KpiDimension.OPERATOR, i) for i in filters.operator_ids),
    ]
    dimension, key = chosen[0] if chosen else (KpiDimension.ALL, UNKNOWN)
    if len(chosen) > 1 or dimension not in dimensions:
        return None
    in_period = KpiDaily.day.between(filters.first, filters.last)
    return select(KpiDaily.__table__).where(KpiDaily.dimension == dimension, KpiDaily.key == key, in_period)


def grouped(query: Select[Any], by: GroupBy) -> Select[Any]:
    """Split a counting query over `Lead`: one row, with its `key`, for every group that has leads.

    The largest group comes first; days come in their order.
    """
    key = GROUP_COLUMNS[by]
    order = [key] if by == GroupBy.DAY else [func.count().desc(), key.nulls_last()]
    return query.add_columns(key.label("key")).group_by(key).order_by(*order)


def nothing_arrived(db: Session, filters: Filters) -> bool:
    """True when the period has no cards at all, whatever the other filters say.

    Then even "0 leads" would be a guess: the export may simply not cover these days (TZ 4.7).
    """
    in_period = Lead.received_day.between(filters.first, filters.last)
    return db.scalar(select(Lead.id).where(in_period).limit(1)) is None


def nothing_done(db: Session, filters: Filters) -> bool:
    """The same for the work of operators: no reaction and no comment of anybody in the period."""
    in_period = LeadEvent.occurred_day.between(filters.first, filters.last)
    return db.scalar(select(LeadEvent.id).where(in_period).limit(1)) is None


def has_work_data(db: Session) -> bool:
    """False until the first reaction or comment is loaded. They come with a file of their own, the history of
    the discussion group: without it "nobody has called" would be a guess, not a zero (TZ 4.7)."""
    return db.scalar(select(LeadEvent.id).limit(1)) is not None


def share(part: float | None, whole: float | None) -> float | None:
    """`part / whole`, or None when that is not defined."""
    return None if part is None or not whole else part / whole


def change(current: float | None, previous: float | None) -> float | None:
    """Growth of a number against the previous period: 0.25 is a quarter more, -1.0 is nothing left.

    Shares are compared by their difference, in percentage points.
    """
    return None if current is None or not previous else (current - previous) / previous


def _traits(filters: Filters) -> list[ColumnElement[bool]]:
    chosen = {
        Lead.course_id: filters.course_ids,
        Lead.district_id: filters.district_ids,
        Lead.source_id: filters.source_ids,
    }
    return [_one_of(column, ids) for column, ids in chosen.items() if ids]


def _operators(filters: Filters) -> ColumnElement[bool]:
    return _one_of(LeadEvent.operator_id, filters.operator_ids)


def _one_of(column: InstrumentedAttribute[Any], ids: Collection[int]) -> ColumnElement[bool]:
    known = [i for i in ids if i != UNKNOWN]
    options = [column.in_(known)] if known else []
    if UNKNOWN in ids:
        options.append(column.is_(None))
    return or_(*options)
