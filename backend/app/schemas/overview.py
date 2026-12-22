"""The home page: tiles, a chart and what needs attention (TZ 4.8, page 2)."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from app.schemas.indicators import Money, Period, StatusCounts
from app.schemas.operators import Work, WorkDay
from app.services.metrics.ads import NoSpend


class CountTile(BaseModel):
    """A number and the one it is compared with."""

    value: int | None
    previous: int | None
    change: float | None = Field(description="0.25 is a quarter more; null when it cannot be calculated")


class LeadsTile(CountTile):
    persons: int | None = Field(description="Different people among them")


class ShareTile(BaseModel):
    value: float | None
    previous: float | None
    change: float | None = Field(description="Difference in points: 0.05 is five percentage points more")


class CoverageTile(ShareTile):
    """The share of the leads that are in the voucher system; null until a voucher list is imported."""

    leads: int | None
    found: int | None
    to_check: int | None = Field(
        description="Part of `found`: somebody should check, the rules were not sure"
    )


class NeglectedTile(BaseModel):
    count: int | None
    hours: float = Field(description="Leads count as neglected after so many working hours")


class LeadCost(BaseModel):
    """What one lead cost in one currency."""

    currency: str = Field(description="As in the advertising report; empty when it does not tell")
    spend: Money
    value: Money | None = Field(description="null: there was spend, but no lead")
    previous: Money | None
    change: float | None


class CostTile(BaseModel):
    costs: list[LeadCost] = Field(description="One per currency: they are never added up")
    reason: NoSpend | None = Field(description="Why there are no costs")
    first_day: date | None = Field(
        description="The part of the period that the imported reports cover; null when there is a reason"
    )
    last_day: date | None


class OverviewTiles(BaseModel):
    today_leads: CountTile = Field(description="Compared with yesterday")
    week_keladi: CountTile = Field(
        description='Leads of this week that are "keladi" now, compared with the same days of last week'
    )
    leads: LeadsTile = Field(description="Of the period, compared with the previous one")
    processed_share: ShareTile = Field(description="null with an operator filter, where it is always 100 %")
    neglected: NeglectedTile = Field(description="`count` is null with an operator filter: always 0")
    voucher_coverage: CoverageTile
    not_admitted: int | None = Field(
        description="Students who may not take the exam, in groups that had a lesson lately. Follows only "
        "the course filter; null without any attendance and for operators"
    )
    cost_per_lead: CostTile | None = Field(description="null for operators")


class OperatorWork(BaseModel):
    """What the chosen operators did, by the day of the work. An operator sees his own work."""

    today: CountTile = Field(description="Leads handled today, compared with yesterday")
    week_keladi: CountTile = Field(
        description='Leads they marked "keladi" this week, compared with the same days of last week'
    )
    handled: CountTile = Field(description="Leads handled in the period, compared with the previous one")
    period: Work | None = Field(description="The whole period; null when nobody did anything in it")
    series: list[WorkDay] = Field(description="The last 30 days")


class OverviewDay(BaseModel):
    """Leads that arrived on one day."""

    day: date
    leads: int
    processed: int
    keladi: int
    in_voucher: int | None


class AlertCode(StrEnum):
    """What needs attention, the more urgent first."""

    STUDENTS_NOT_ADMITTED = "students_not_admitted"
    STUDENTS_CANNOT_REACH = "students_cannot_reach"  # too few hours even without another absence
    NEGLECTED_LEADS = "neglected_leads"
    STUDENTS_BEHIND_PACE = "students_behind_pace"  # too few hours if they go on like this
    IMPORT_FAILED = "import_failed"
    IMPORT_STALE = "import_stale"
    UNRECOGNIZED_CARDS = "unrecognized_cards"  # of the last 30 days, like the next one
    UNKNOWN_COURSES = "unknown_courses"
    IMPORT_MISSING = "import_missing"


class Severity(StrEnum):
    CRITICAL = "critical"
    WARNING = "warning"
    INFO = "info"


class AlertTarget(StrEnum):
    """The page that helps."""

    LEADS = "leads"
    GROUPS = "groups"
    IMPORT = "import"
    SETTINGS = "settings"


class Alert(BaseModel):
    code: AlertCode
    severity: Severity
    count: int | None = Field(description="Leads, students, cards or files; null: nothing to count")
    params: dict[str, str | int | float] = Field(description="For the text, depending on the code")
    target: AlertTarget


class Overview(BaseModel):
    period: Period
    previous_period: Period
    as_of: datetime | None = Field(description="The latest moment the data knows about")
    tiles: OverviewTiles
    statuses: StatusCounts | None = Field(description="Leads of the period by their current status")
    work: OperatorWork | None = Field(description="Only for operators and with an operator filter")
    series: list[OverviewDay] = Field(description="The last 30 days; empty when no lead arrived in them")
    alerts: list[Alert] = Field(description="Most urgent first; empty for operators")
