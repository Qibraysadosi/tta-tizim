"""The page "Reklama" (TZ 4.8, page 9)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import Db, require
from app.api.filters import ReportFilters
from app.core.permissions import Permission
from app.schemas.ads import AdDay, AdLeads, Ads, AdSummary, Campaign
from app.schemas.indicators import Period
from app.services.metrics import ads as metrics
from app.services.metrics.ads import ad_summary, campaigns, daily_spend
from app.services.metrics.coverage import voucher_coverage
from app.services.metrics.daily import daily_series
from app.services.metrics.filters import Filters
from app.services.metrics.leads import lead_counts

router = APIRouter(prefix="/ads", tags=["ads"], dependencies=[Depends(require(Permission.ALL_VIEW))])


@router.get("", summary="Spend, costs per lead and campaigns")
def show_ads(db: Db, filters: ReportFilters, by_ad_set: bool = False) -> Ads:
    """Reports know neither districts nor operators: with such a filter there is a reason instead of costs.

    Costs are about the days that the imported reports cover, `summary.first_day` to `summary.last_day`.
    """
    previous, summary = filters.previous(), ad_summary(db, filters)
    return Ads(
        period=Period.of(filters),
        previous_period=Period.of(previous),
        summary=AdSummary.model_validate(summary),
        previous=AdSummary.model_validate(ad_summary(db, previous)),
        leads=_leads(db, filters, summary),
        days=_days(db, filters),
        campaigns=[Campaign.model_validate(row) for row in campaigns(db, filters, by_ad_set=by_ad_set)],
    )


def _leads(db: Session, filters: Filters, summary: metrics.AdSummary) -> AdLeads | None:
    if summary.first_day is None or summary.last_day is None:
        return None
    covered = replace(filters, first=summary.first_day, last=summary.last_day)
    counts, coverage = lead_counts(db, covered), voucher_coverage(db, covered)
    if counts is None or coverage is None:
        return None
    return AdLeads(
        leads=counts.leads,
        keladi=counts.statuses.keladi,
        found=coverage.found,
        to_check=coverage.to_check,
    )


def _days(db: Session, filters: Filters) -> list[AdDay]:
    """Spend and leads side by side, one row per day."""
    spend: defaultdict[date, dict[str, Decimal | None]] = defaultdict(dict)
    for item in daily_spend(db, filters):
        spend[item.day][item.currency] = item.spend
    leads = {point.day: point.leads for point in daily_series(db, filters)} if spend else {}
    return [AdDay(day=day, leads=leads.get(day), spend=amounts) for day, amounts in sorted(spend.items())]
