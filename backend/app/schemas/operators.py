"""What the call-centre operators did in a period, by the day of the work (TZ 4.7)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field

from app.schemas.indicators import Named, Period, ResponseTimes, Result, StatusCounts


class Work(Result):
    """Work of one operator, or of several operators together."""

    handled: int = Field(description="Different leads with at least one reaction or comment")
    statuses: StatusCounts = Field(description="How the work on these leads ended, as the operator marked it")
    comments: int
    response: ResponseTimes = Field(description="Leads that this operator was the first to answer")


class OperatorRow(BaseModel):
    operator: Named | None = Field(description="null: the source does not tell who it was")
    work: Work


class OperatorTable(BaseModel):
    period: Period
    rows: list[OperatorRow] = Field(
        description="Operators who did something: most leads first, the unknown one last"
    )
    total: Work | None = Field(
        description="A lead of two operators counts once; null when nobody did anything in the period"
    )


class WorkDay(Result):
    day: date
    handled: int
    statuses: StatusCounts


class OperatorDay(BaseModel):
    day: date
    handled: int
    keladi: int


class OperatorDays(BaseModel):
    operator: Named | None = Field(description="null: the source does not tell who it was")
    days: list[OperatorDay] = Field(description="Every day of the period")


class OperatorsDaily(BaseModel):
    """The work day by day. A lead handled on two days counts on both: days do not add up to a period."""

    period: Period
    total: list[WorkDay] = Field(description="All chosen operators together; empty when nobody did anything")
    operators: list[OperatorDays] = Field(description="By name, the unknown operator last")
