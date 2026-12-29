"""What advertising cost, and what one lead, one visitor and one voucher cost (TZ 4.7, QARORLAR 26).

Amounts in different currencies are never added up, so every result names its currency.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import ColumnElement, case, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.core.clock import local_day
from app.models import AdSpend, ImportBatch, Lead, Source
from app.models.enums import ImportKind, ImportStatus, SourceCode
from app.services.metrics.coverage import Coverage, voucher_coverage
from app.services.metrics.filters import UNKNOWN, Filters, Gap, share
from app.services.metrics.leads import LeadCounts, data_as_of, lead_counts

DAY = timedelta(days=1)
# Adverts rest for a weekend, and then a report ends or begins a little earlier than its period.
MAX_PAUSE = timedelta(days=3)


class NoSpend(StrEnum):
    """Why there is no spend to show."""

    # No row of a report fits. That is not a zero: the days may not be imported yet, or the course may be
    # missing in the name of its campaign.
    NO_DATA = "no_data"
    # There was spend, but only on days whose leads are not loaded yet: the two files are exported one by one.
    LEADS_NOT_LOADED = "leads_not_loaded"
    # Reports know neither districts nor operators nor other sources. And campaigns without a course have
    # nothing to do with the leads whose course was not recognised.
    NOT_ATTRIBUTABLE = "not_attributable"


@dataclass(frozen=True, slots=True)
class AdCosts:
    """Spend of a period in one currency. A cost is None when there is nothing to divide by."""

    currency: str  # as in the report, "" when it does not tell
    spend: Decimal
    per_lead: Decimal | None
    per_keladi: Decimal | None  # by the leads whose current status is "keladi"
    per_voucher: Decimal | None  # by the leads that are in the voucher system


@dataclass(frozen=True, slots=True)
class AdSummary:
    """Spend and costs of the days `first_day`..`last_day`: the same ones for both, see `covered_days`."""

    costs: tuple[AdCosts, ...]  # one per currency, empty when there is a reason
    reason: NoSpend | None
    first_day: date | None = None
    last_day: date | None = None
    leads: LeadCounts | None = None  # what the spend was divided by; None: nothing arrived in these days
    coverage: Coverage | None = None  # None: the same, or the caller did not want it to be counted
    gaps: tuple[Gap, ...] = ()  # days in between that no report covers: they are in none of the numbers


@dataclass(frozen=True, slots=True)
class SpendDay:
    day: date
    currency: str
    spend: Decimal | None  # None: not one of the `covered_days`


@dataclass(frozen=True, slots=True)
class AdResult:
    """One campaign or ad set in one currency.

    A number is None when a report has no such column. Then even the sum of the other days is not given: it
    would look like the number of the whole period.
    """

    campaign: str
    ad_set: str | None  # None in the table of campaigns, and when the report does not tell
    currency: str
    spend: Decimal
    impressions: int | None
    clicks: int | None
    reported_leads: int | None  # counted by the advertising account, not in the channel

    @property
    def click_rate(self) -> float | None:
        """CTR: which part of the impressions was clicked."""
        return share(self.clicks, self.impressions)

    @property
    def per_reported_lead(self) -> Decimal | None:
        return _cost(self.spend, self.reported_leads)


def _unreported_days(db: Session) -> Iterator[Gap]:
    """What lies between the imported reports and belongs to none of them. Nobody knows what was spent then:
    the leads of these days would make adverts look too cheap. Days without spend inside one report are known.
    """
    done = (ImportBatch.kind == ImportKind.ADS, ImportBatch.status == ImportStatus.DONE)
    readings = select(ImportBatch.sha256, ImportBatch.summary).where(*done)
    # Of every file the last one counts: an earlier one had perhaps taken another column for the day.
    summaries = dict(db.execute(readings.order_by(ImportBatch.finished_at, ImportBatch.id)).tuples().all())
    reports = sorted((s["first_day"], s["last_day"]) for s in summaries.values() if "first_day" in s)
    known_until: date | None = None
    for first, last in (map(date.fromisoformat, days) for days in reports):
        if known_until and first - known_until > MAX_PAUSE:
            yield Gap(known_until + DAY, first - DAY)
        known_until = max(known_until or last, last)


def covered_days(db: Session, filters: Filters, as_of: datetime | None = None) -> Filters | None:
    """The part of the period for which both the spend and the leads are loaded; None when there is none.

    Leads of the days after the last report would make adverts look the cheaper, the longer ago the report was
    uploaded; spend of the days before the first lead or after the last one makes them look the dearer. The
    day of the last lead counts, although it may not be over. All days are whole ones, because reports know no
    time of day. Days between two reports that none of them covers are `gaps` of the result.

    `as_of` is the result of `data_as_of` for whoever has it already.
    """
    as_of = as_of or data_as_of(db)
    first, last = db.execute(select(func.min(AdSpend.day), func.max(AdSpend.day))).tuples().one()
    first_lead = db.scalar(select(func.min(Lead.received_day)))
    if as_of is None or first is None or first_lead is None:
        return None
    first, last = max(filters.first, first, first_lead), min(filters.last, last, local_day(as_of))
    gaps = []
    for gap in _unreported_days(db):
        if gap.first_day <= first <= gap.last_day:
            first = gap.last_day + DAY
        elif gap.first_day <= last <= gap.last_day:
            last = gap.first_day - DAY
        elif first < gap.first_day <= last:
            gaps.append(gap)
    return replace(filters, first=first, last=last, until=None, gaps=tuple(gaps)) if first <= last else None


def ad_summary(
    db: Session,
    filters: Filters,
    *,
    as_of: datetime | None = None,
    count_leads: Callable[[Session, Filters], LeadCounts | None] = lead_counts,
    count_vouchers: Callable[[Session, Filters], Coverage | None] | None = voucher_coverage,
) -> AdSummary:
    """Spend of the period and what the leads with the same filters cost.

    A page that shows these counts anyway can pass functions that remember them, and None for the vouchers
    when it does not show their price.
    """
    if not _is_attributable(db, filters):
        return AdSummary((), NoSpend.NOT_ATTRIBUTABLE)
    covered = covered_days(db, filters, as_of)
    spent: Sequence[tuple[str, Decimal]] = []
    if covered:
        query = select(AdSpend.currency, func.sum(AdSpend.spend)).where(*_conditions(covered))
        spent = db.execute(query.group_by(AdSpend.currency).order_by(AdSpend.currency)).tuples().all()
    if not covered or not spent:
        is_later = db.scalar(select(AdSpend.id).where(*_conditions(filters)).limit(1)) is not None
        return AdSummary((), NoSpend.LEADS_NOT_LOADED if is_later else NoSpend.NO_DATA)
    counts = count_leads(db, covered)
    coverage = count_vouchers(db, covered) if count_vouchers else None
    leads = counts.leads if counts else None
    keladi = counts.statuses.keladi if counts and counts.statuses else None
    found = coverage.found if coverage else None
    costs = [
        AdCosts(currency, spend, _cost(spend, leads), _cost(spend, keladi), _cost(spend, found))
        for currency, spend in spent
    ]
    return AdSummary(tuple(costs), None, covered.first, covered.last, counts, coverage, covered.gaps)


def daily_spend(db: Session, filters: Filters, *, as_of: datetime | None = None) -> list[SpendDay]:
    """Every day of the period for each currency; empty when `ad_summary` gives a reason. The days add up to
    its spend.
    """
    covered = covered_days(db, filters, as_of) if _is_attributable(db, filters) else None
    if not covered:
        return []
    query = select(AdSpend.currency, AdSpend.day, func.sum(AdSpend.spend)).where(*_conditions(covered))
    rows = db.execute(query.group_by(AdSpend.currency, AdSpend.day))
    spent = {(currency, day): spend for currency, day, spend in rows}
    known = set(covered.each_day())
    return [
        SpendDay(day, currency, spent.get((currency, day), Decimal(0)) if day in known else None)
        for currency in sorted({currency for currency, _day in spent})
        for day in filters.each_day()
    ]


def campaigns(
    db: Session, filters: Filters, *, by_ad_set: bool = False, as_of: datetime | None = None
) -> list[AdResult]:
    """Results per campaign or ad set, the most expensive first; empty when `ad_summary` gives a reason. They
    add up to its spend, too.
    """
    covered = covered_days(db, filters, as_of) if _is_attributable(db, filters) else None
    if not covered:
        return []
    keys = [AdSpend.campaign, AdSpend.ad_set] if by_ad_set else [AdSpend.campaign]
    spend = func.sum(AdSpend.spend)
    query = (
        select(
            *keys,
            AdSpend.currency,
            spend.label("spend"),
            _full_sum(AdSpend.impressions).label("impressions"),
            _full_sum(AdSpend.clicks).label("clicks"),
            _full_sum(AdSpend.reported_leads).label("reported_leads"),
        )
        .where(*_conditions(covered))
        .group_by(*keys, AdSpend.currency)
        .order_by(AdSpend.currency, spend.desc(), *(key.nulls_last() for key in keys))
    )
    return [
        AdResult(
            campaign=row.campaign,
            ad_set=row.ad_set if by_ad_set else None,
            currency=row.currency,
            spend=row.spend,
            impressions=row.impressions,
            clicks=row.clicks,
            reported_leads=row.reported_leads,
        )
        for row in db.execute(query)
    ]


def _is_attributable(db: Session, filters: Filters) -> bool:
    """Can the spend be told for these filters? Adverts only bring leads through the Meta form."""
    if filters.district_ids or filters.operator_ids or UNKNOWN in filters.course_ids:
        return False
    if not filters.source_ids:
        return True
    return db.scalar(select(Source.id).where(Source.code == SourceCode.META_FORM)) in filters.source_ids


def _conditions(filters: Filters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = [AdSpend.day.between(filters.first, filters.last)]
    if filters.course_ids:
        conditions.append(AdSpend.course_id.in_(filters.course_ids))
    return conditions


def _full_sum(column: InstrumentedAttribute[int | None]) -> ColumnElement[int | None]:
    """Sum of a column, NULL as soon as one of the rows has no value."""
    return case((func.count(column) == func.count(), func.sum(column)))


def _cost(spend: Decimal, count: int | None) -> Decimal | None:
    return spend / count if count else None
