"""The page "Reklama" (TZ 4.8, page 9)."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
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
from app.services.metrics.daily import daily_series
from app.services.metrics.filters import Filters
from app.services.metrics.leads import data_as_of

router = APIRouter(prefix="/ads", tags=["ads"], dependencies=[Depends(require(Permission.ALL_VIEW))])


@router.get("", summary="Spend, costs per lead and campaigns")
def show_ads(db: Db, filters: ReportFilters, by_ad_set: bool = False) -> Ads:
    """Reports know neither districts nor operators: with such a filter there is a reason instead of costs.

    All numbers are about the days for which both the reports and the leads are loaded, `summary.first_day` to
    `summary.last_day`.
    """
    as_of = data_as_of(db)
    previous, summary = filters.previous(), ad_summary(db, filters, as_of=as_of)
    return Ads(
        period=Period.of(filters),
        previous_period=Period.of(previous),
        summary=AdSummary.model_validate(summary),
        previous=AdSummary.model_validate(ad_summary(db, previous, as_of=as_of)),
        leads=_leads(summary),
        days=_days(db, filters, as_of),
        campaigns=[
            Campaign.model_validate(row) for row in campaigns(db, filters, by_ad_set=by_ad_set, as_of=as_of)
        ],
    )


def _leads(summary: metrics.AdSummary) -> AdLeads | None:
    if summary.leads is None or summary.coverage is None:
        return None
    return AdLeads(
        leads=summary.leads.leads,
        keladi=summary.leads.statuses.keladi if summary.leads.statuses else None,
        found=summary.coverage.found,
        to_check=summary.coverage.to_check,
        several=summary.coverage.several,
    )


def _days(db: Session, filters: Filters, as_of: datetime | None) -> list[AdDay]:
    """Spend and leads side by side, one row per day."""
    spend: defaultdict[date, dict[str, Decimal | None]] = defaultdict(dict)
    for item in daily_spend(db, filters, as_of=as_of):
        spend[item.day][item.currency] = item.spend
    leads = {point.day: point.leads for point in daily_series(db, filters)} if spend else {}
    return [AdDay(day=day, leads=leads.get(day), spend=amounts) for day, amounts in sorted(spend.items())]
