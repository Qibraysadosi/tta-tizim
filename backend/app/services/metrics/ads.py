"""What advertising cost, and what one lead, one visitor and one voucher cost (TZ 4.7, QARORLAR 26).

Amounts in different currencies are never added up, so every result names its currency.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import ColumnElement, case, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.models import AdSpend, Source
from app.models.enums import SourceCode
from app.services.metrics.coverage import Coverage, voucher_coverage
from app.services.metrics.filters import UNKNOWN, Filters, share
from app.services.metrics.leads import LeadCounts, lead_counts


class NoSpend(StrEnum):
    """Why there is no spend to show."""

    # No row of a report fits. That is not a zero: the days may not be imported yet, or the course may be
    # missing in the name of its campaign.
    NO_DATA = "no_data"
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
    """Spend and costs of the days that the reports cover: `first_day`..`last_day` inside the period.

    Leads of the days after the last report are left out. Otherwise adverts would look the cheaper, the longer
    ago their report was uploaded.
    """

    costs: tuple[AdCosts, ...]  # one per currency, empty when there is a reason
    reason: NoSpend | None
    first_day: date | None = None
    last_day: date | None = None
    leads: LeadCounts | None = None  # what the spend was divided by; None: nothing arrived in these days
    coverage: Coverage | None = None


@dataclass(frozen=True, slots=True)
class SpendDay:
    day: date
    currency: str
    spend: Decimal | None  # None: before the first or after the last day of the imported reports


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


def ad_summary(
    db: Session,
    filters: Filters,
    *,
    count_leads: Callable[[Session, Filters], LeadCounts | None] = lead_counts,
    count_vouchers: Callable[[Session, Filters], Coverage | None] = voucher_coverage,
) -> AdSummary:
    """Spend of the period and what the leads with the same filters cost.

    A page that shows these counts anyway can pass functions that remember them.
    """
    if not _is_attributable(db, filters):
        return AdSummary((), NoSpend.NOT_ATTRIBUTABLE)
    query = select(AdSpend.currency, func.sum(AdSpend.spend)).where(*_conditions(filters))
    spent = db.execute(query.group_by(AdSpend.currency).order_by(AdSpend.currency)).tuples().all()
    if not spent:
        return AdSummary((), NoSpend.NO_DATA)
    first, last = _reported_days(db)
    covered = replace(filters, first=max(filters.first, first), last=min(filters.last, last))
    counts, coverage = count_leads(db, covered), count_vouchers(db, covered)
    leads = counts.leads if counts else None
    keladi = counts.statuses.keladi if counts else None
    found = coverage.found if coverage else None
    costs = [
        AdCosts(currency, spend, _cost(spend, leads), _cost(spend, keladi), _cost(spend, found))
        for currency, spend in spent
    ]
    return AdSummary(tuple(costs), None, covered.first, covered.last, counts, coverage)


def daily_spend(db: Session, filters: Filters) -> list[SpendDay]:
    """Every day of the period for each currency; empty when `ad_summary` gives a reason."""
    if not _is_attributable(db, filters):
        return []
    query = select(AdSpend.currency, AdSpend.day, func.sum(AdSpend.spend)).where(*_conditions(filters))
    rows = db.execute(query.group_by(AdSpend.currency, AdSpend.day))
    spent = {(currency, day): spend for currency, day, spend in rows}
    if not spent:
        return []
    first, last = _reported_days(db)
    return [
        SpendDay(day, currency, spent.get((currency, day), Decimal(0)) if first <= day <= last else None)
        for currency in sorted({currency for currency, _day in spent})
        for day in filters.each_day()
    ]


def campaigns(db: Session, filters: Filters, *, by_ad_set: bool = False) -> list[AdResult]:
    """Results per campaign or ad set, the most expensive first; empty when `ad_summary` gives a reason."""
    if not _is_attributable(db, filters):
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
        .where(*_conditions(filters))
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


def _reported_days(db: Session) -> tuple[date, date]:
    """First and last day of all imported reports; there must be at least one."""
    first, last = db.execute(select(func.min(AdSpend.day), func.max(AdSpend.day))).tuples().one()
    return first, last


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
