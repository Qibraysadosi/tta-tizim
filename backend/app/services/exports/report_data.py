"""Everything a report shows, read from services/metrics in one place (TZ 4.7, 4.10).

The modules that build the documents get these numbers ready: they neither ask the database nor calculate.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import local_day, utc_now
from app.models import Organization
from app.schemas.indicators import Named, NamedDistrict
from app.services.app_settings import AppSettings
from app.services.exports import texts as t
from app.services.lead_queries import course_names, district_names, operator_names, source_names
from app.services.metrics.ads import AdSummary, SpendDay, ad_summary, daily_spend
from app.services.metrics.coverage import Coverage, CoverageGroup, coverage_by, voucher_coverage
from app.services.metrics.daily import DailyPoint, daily_series
from app.services.metrics.exam import ExamLists, exam_lists
from app.services.metrics.filters import UNKNOWN, Filters, GroupBy
from app.services.metrics.funnel import Funnel, FunnelGroup, funnel, funnel_by
from app.services.metrics.leads import (
    LeadCounts,
    LeadGroup,
    Neglected,
    ResponseTimes,
    StatusCounts,
    breakdown,
    data_as_of,
    has_answers,
    lead_counts,
    neglected_leads,
    response_times,
)
from app.services.metrics.operators import OperatorTable, operator_table

MONTH = timedelta(days=30)


@dataclass(frozen=True, slots=True)
class Names:
    """Names of the dictionaries by id."""

    courses: Mapping[int | None, Named]
    districts: Mapping[int | None, NamedDistrict]
    sources: Mapping[int | None, Named]
    operators: Mapping[int | None, Named]

    @classmethod
    def load(cls, db: Session) -> Names:
        return cls(course_names(db), district_names(db), source_names(db), operator_names(db))


@dataclass(frozen=True, slots=True)
class Heading:
    """What every report says about itself, so that it can be understood without the panel."""

    organization: str
    filters: Filters
    names: Names
    as_of: datetime | None  # the moment the numbers describe; None: the database is empty
    created_at: datetime

    @classmethod
    def load(cls, db: Session, filters: Filters) -> Heading:
        return cls(organization_name(db), filters, Names.load(db), data_as_of(db), utc_now())

    @property
    def is_complete(self) -> bool:
        """False when the period was not over yet at the moment of the data: its numbers will still grow."""
        return self.as_of is not None and local_day(self.as_of) > self.filters.last

    def chosen_filters(self) -> str:
        """The filters in words; empty when the report covers everybody."""
        parts = (
            (t.FILTER_COURSE, self.names.courses, self.filters.course_ids, t.UNKNOWN_COURSE),
            (t.FILTER_DISTRICT, self.names.districts, self.filters.district_ids, t.UNKNOWN_DISTRICT),
            (t.FILTER_SOURCE, self.names.sources, self.filters.source_ids, ""),
            (t.FILTER_OPERATOR, self.names.operators, self.filters.operator_ids, t.UNKNOWN_OPERATOR),
        )
        return "; ".join(
            text.format(names=chosen_names(names, ids, unknown)) for text, names, ids, unknown in parts if ids
        )


def organization_name(db: Session) -> str:
    return db.scalar(select(Organization.name).order_by(Organization.id).limit(1)) or t.ORGANIZATION


@dataclass(frozen=True, slots=True)
class PeriodNumbers:
    """The main indicators of one period."""

    counts: LeadCounts | None  # None: nothing at all arrived in the period
    processed_share: float | None
    neglected: Neglected | None
    response: ResponseTimes
    coverage: Coverage | None
    ads: AdSummary

    @classmethod
    def load(cls, db: Session, filters: Filters, settings: AppSettings) -> PeriodNumbers:
        """Untouched leads belong to no operator: with an operator filter the share of processed leads would
        always be 100 % and the neglected ones 0. The home page leaves them out too.
        """
        counts = lead_counts(db, filters)
        everybody = not filters.operator_ids
        return cls(
            counts=counts,
            processed_share=counts.processed_share if counts and everybody else None,
            neglected=neglected_leads(db, filters, settings, limit=0) if everybody else None,
            response=response_times(db, filters),
            coverage=voucher_coverage(db, filters),
            ads=ad_summary(db, filters),
        )


@dataclass(frozen=True, slots=True)
class GroupRow:
    """Leads of one course or district, with their number in the previous period."""

    key: int | None  # None: not recognised
    counts: LeadCounts
    before: int | None


@dataclass(frozen=True, slots=True)
class PeriodReport:
    """The weekly and the monthly report."""

    heading: Heading
    neglect_hours: float
    recent_days: int
    has_work: bool  # False: the answers of the period are not loaded, nothing is known about the operators
    current: PeriodNumbers
    previous: PeriodNumbers
    exam: ExamLists | None
    days: list[DailyPoint]
    spend: list[SpendDay]
    operators: OperatorTable
    courses: list[GroupRow]
    districts: list[GroupRow]
    funnel: Funnel | None
    funnel_before: Funnel | None
    course_funnels: list[FunnelGroup]
    source_funnels: list[FunnelGroup]
    course_coverage: list[CoverageGroup]
    district_coverage: list[CoverageGroup]


def load_period_report(db: Session, filters: Filters, settings: AppSettings) -> PeriodReport:
    before = filters.previous()
    current = PeriodNumbers.load(db, filters, settings)
    previous = PeriodNumbers.load(db, before, settings)

    def groups(by: GroupBy) -> list[GroupRow]:
        is_known = previous.counts is not None
        return _with_previous(breakdown(db, filters, by), breakdown(db, before, by), is_known=is_known)

    return PeriodReport(
        heading=Heading.load(db, filters),
        neglect_hours=settings.leads.neglect_hours,
        recent_days=settings.exam.recent_days,
        has_work=has_answers(db, filters),
        current=current,
        previous=previous,
        exam=exam_lists(db, settings, filters.course_ids, recent_only=True),
        days=daily_series(db, filters),
        spend=daily_spend(db, filters),
        operators=operator_table(db, filters, settings),
        courses=groups(GroupBy.COURSE) if current.counts else [],
        districts=groups(GroupBy.DISTRICT) if current.counts else [],
        funnel=funnel(db, filters),
        funnel_before=funnel(db, before),
        course_funnels=funnel_by(db, filters, GroupBy.COURSE),
        source_funnels=funnel_by(db, filters, GroupBy.SOURCE),
        course_coverage=coverage_by(db, filters, GroupBy.COURSE),
        district_coverage=coverage_by(db, filters, GroupBy.DISTRICT),
    )


@dataclass(frozen=True, slots=True)
class DailySummary:
    """One day on one page. The last 30 days stand beside what a single day cannot tell.

    A lead of yesterday evening that nobody has touched is neglected only today, and people reach the voucher
    system days after their application.
    """

    heading: Heading
    neglect_hours: float
    has_work: bool  # see `PeriodReport`
    today: PeriodNumbers
    yesterday: PeriodNumbers
    month_neglected: Neglected | None
    month_coverage: Coverage | None
    exam: ExamLists | None
    courses: list[LeadGroup]
    operators: OperatorTable


def load_daily_summary(db: Session, day: date, settings: AppSettings) -> DailySummary:
    filters = Filters(day, day)
    month = replace(filters, first=day - MONTH + timedelta(days=1))
    return DailySummary(
        heading=Heading.load(db, filters),
        neglect_hours=settings.leads.neglect_hours,
        has_work=has_answers(db, filters),
        today=PeriodNumbers.load(db, filters, settings),
        yesterday=PeriodNumbers.load(db, filters.shifted(-1), settings),
        month_neglected=neglected_leads(db, month, settings, limit=0),
        month_coverage=voucher_coverage(db, month),
        exam=exam_lists(db, settings, recent_only=True),
        courses=breakdown(db, filters, GroupBy.COURSE),
        operators=operator_table(db, filters, settings),
    )


def label(names: Mapping[int | None, Named], key: object, unknown: str) -> str:
    """Name of a row; `key` is an id, or None for what was not recognised."""
    name = names.get(key) if isinstance(key, int) else None
    return name.name if name else unknown


def chosen_names(names: Mapping[int | None, Named], ids: Collection[int], unknown: str) -> str:
    """The values of a filter in words."""
    return ", ".join(unknown if i == UNKNOWN else label(names, i, f"№ {i}") for i in ids)


def _with_previous(
    current: Iterable[LeadGroup], before: Iterable[LeadGroup], *, is_known: bool
) -> list[GroupRow]:
    """The largest group first, what was not recognised last.

    A course that nobody has chosen this time stays in the table: that is exactly what one should notice.
    """
    earlier = {group.key: group.counts.leads for group in before}
    now = {group.key: group.counts for group in current}
    # Of the others nobody was called either, unless that is unknown for all of them.
    has_work = all(counts.processed is not None for counts in now.values())
    nobody = LeadCounts(0, 0, 0 if has_work else None, StatusCounts() if has_work else None)
    rows = [
        GroupRow(
            key=key if isinstance(key, int) else None,
            counts=now.get(key, nobody),
            before=earlier.get(key, 0) if is_known else None,
        )
        for key in dict.fromkeys([*now, *earlier])
    ]
    return sorted(rows, key=lambda row: row.key is None)
