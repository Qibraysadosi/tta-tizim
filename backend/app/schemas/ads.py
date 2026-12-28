"""What advertising cost and what it brought (TZ 4.7, 4.8 page 9). Currencies are never added up."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field

from app.schemas.indicators import Money, Period, Result
from app.services.metrics.ads import NoSpend


class AdCosts(Result):
    """Spend in one currency. A cost is null when there is nothing to divide by."""

    currency: str = Field(description="As in the report; empty when it does not tell")
    spend: Money
    per_lead: Money | None
    per_keladi: Money | None = Field(description='By the leads that are "keladi" now')
    per_voucher: Money | None = Field(description="By the leads that are in the voucher system")


class Gap(Result):
    first_day: date
    last_day: date


class AdSummary(Result):
    costs: list[AdCosts] = Field(description="One per currency; empty when there is a reason")
    reason: NoSpend | None = Field(description="Why there is no spend to show")
    first_day: date | None = Field(
        description="The part of the period for which both the reports and the leads are loaded; null when "
        "there is a reason"
    )
    last_day: date | None
    gaps: list[Gap] = Field(
        description="Days in between that lie between two reports: they are in none of the numbers"
    )


class AdLeads(BaseModel):
    """The leads that the spend is divided by, those of the same days."""

    leads: int
    keladi: int | None = Field(description="null: no work of the operators was ever loaded")
    found: int | None = Field(description="In the voucher system; null until a voucher list is imported")
    to_check: int | None = Field(description="Part of `found`: the rules were not sure")
    several: int | None = Field(description="Another part of `found`: several people fitted equally well")


class AdDay(BaseModel):
    day: date
    leads: int | None
    spend: dict[str, Money | None] = Field(
        description="By currency; null: not one of the days `summary.first_day` to `summary.last_day`, or "
        "in one of the `summary.gaps`"
    )


class Campaign(Result):
    """A number is null when the report has no such column."""

    campaign: str
    ad_set: str | None = Field(description="Only with `by_ad_set`")
    currency: str
    spend: Money
    impressions: int | None
    clicks: int | None
    click_rate: float | None = Field(description="Part of the impressions that was clicked (CTR)")
    reported_leads: int | None = Field(description="As counted by the advertising account")
    per_reported_lead: Money | None


class Ads(BaseModel):
    period: Period
    previous_period: Period
    summary: AdSummary
    previous: AdSummary
    leads: AdLeads | None = Field(description="null when there is no spend, or no lead arrived")
    days: list[AdDay] = Field(description="Every day of the period; empty without spend")
    campaigns: list[Campaign] = Field(description="By currency, the most expensive first")
