"""Pieces that several pages share, in their questions and in their answers.

In an answer null always means "this cannot be told" and is shown as "—"; a real zero is 0 (TZ 4.7). Shares
are fractions from 0 to 1, times are seconds, days are Tashkent days.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.common import PLAIN_TEXT
from app.services.metrics.filters import UNKNOWN, Filters

# ----------------------------------------------------------------------------------------------- questions
# Ids of a filter; there are fewer districts than the list may hold.
FilterIds = Annotated[list[Annotated[int, Field(ge=UNKNOWN, le=2**31 - 1)]], Field(max_length=300)]
SearchText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100, pattern=PLAIN_TEXT)]


# ------------------------------------------------------------------------------------------------- answers
# An amount as text, "12.50": a number of JavaScript would not keep every digit.
Money = Annotated[Decimal, AfterValidator(lambda amount: amount.quantize(Decimal("0.01"), ROUND_HALF_UP))]


class Result(BaseModel):
    """Filled from the result of a service, attribute by attribute: `Model.model_validate(result)`."""

    model_config = ConfigDict(from_attributes=True)


class Named(Result):
    """An entry of a dictionary, or an operator."""

    id: int
    name: str


class NamedDistrict(Named):
    region: str = Field(description="Districts of two regions may have the same name")


class Period(BaseModel):
    """The days an answer covers, both included."""

    first_day: date
    last_day: date

    @classmethod
    def of(cls, filters: Filters) -> Period:
        return cls(first_day=filters.first, last_day=filters.last)


class StatusCounts(Result):
    """Leads by status; the six numbers together are all leads that were counted."""

    keladi: int
    oylayapti: int
    kotarmadi: int
    rad_etdi: int
    raqam_yoq: int
    none: int = Field(validation_alias="no_status", description="Without a status")


class Durations(Result):
    """Summary of durations in seconds; null when there are none."""

    average: float | None
    median: float | None
    p90: float | None = Field(description="Nine out of ten are not longer")


class ResponseTimes(Result):
    """Time from the arrival of a lead to the first reaction or comment."""

    leads: int = Field(description="Leads with a known answer time; only they are in the numbers")
    calendar: Durations = Field(description="Nights and days off included")
    working: Durations = Field(description="Only working hours")
