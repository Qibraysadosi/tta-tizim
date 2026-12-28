"""The way of the leads from the application to the end of the course (TZ 4.7)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.indicators import Period
from app.services.metrics.filters import GroupBy
from app.services.metrics.funnel import Stage

FunnelGroupBy = Literal[GroupBy.COURSE, GroupBy.DISTRICT, GroupBy.SOURCE]


class FunnelStage(BaseModel):
    """Leads at one stage. Every number is null when what the stage is known from was never loaded: the work
    of the operators for `processed` and `keladi`, a voucher list for the last three.
    """

    stage: Stage
    count: int | None = Field(description="Reached this stage or a later one: never grows along the funnel")
    direct: int | None = Field(description="Meet the condition of this very stage")
    step_share: float | None = Field(
        description="Part of the previous stage; null for the first one and after an unknown one"
    )
    total_share: float | None = Field(description="Part of all leads")
    to_check: int | None = Field(
        description="Only for `voucher`: how many of them somebody should check, the rules were not sure"
    )


class FunnelGroup(BaseModel):
    """The funnel of one course, district or source."""

    id: int | None = Field(description="null: the course or district was not recognised")
    name: str | None
    region: str | None = Field(description="Only for districts")
    stages: list[FunnelStage]


class Funnel(BaseModel):
    period: Period
    stages: list[FunnelStage] = Field(description="Empty when no card arrived in the period")
    groups: list[FunnelGroup] = Field(description="Most leads first; empty without `group_by`")
