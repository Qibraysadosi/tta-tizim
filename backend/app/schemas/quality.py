"""How complete the lead cards are (TZ 4.7)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.indicators import Period, Result


class Defect(Result):
    count: int
    share: float | None = Field(description="Of all cards")


class CardDefects(Result):
    """Cards of a period, unrecognised ones included; one card can have several defects."""

    cards: int
    no_valid_phone: Defect
    unknown_course: Defect = Field(description="Something is written, but it is not in the dictionary")
    no_course: Defect = Field(description="Nothing is written")
    unknown_district: Defect
    no_district: Defect
    without_course: Defect = Field(
        description="Of the cards that could be read; as many as the lead list with `course_id=0` has"
    )
    without_district: Defect
    unrecognized: Defect = Field(description="The card could not be read at all")
    duplicates: Defect = Field(description="Repeated applications of the same person")


class Quality(BaseModel):
    period: Period
    defects: CardDefects | None = Field(description="null when no card arrived in the period")
