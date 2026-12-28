"""What every page needs to know before it can show its filters."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field

from app.schemas.imports import SourceFreshness
from app.schemas.indicators import Named, NamedDistrict, Result


class OrganizationName(Result):
    name: str
    short_name: str


class Option(Named):
    is_active: bool = Field(description="false: no longer used, but old leads may still have it")


class DistrictOption(NamedDistrict):
    is_active: bool


class Meta(BaseModel):
    """Options of the filters in their usual order, days with data, age of every data source."""

    organization: OrganizationName | None = Field(description="null until the dictionaries are filled")
    courses: list[Option]
    districts: list[DistrictOption]
    sources: list[Named]
    operators: list[Option] = Field(description="An operator gets only himself")
    first_day: date | None = Field(description="Day of the first lead; null without any leads")
    last_day: date | None
    has_work: bool = Field(
        description="false: no reaction or comment was ever loaded, so nothing is known about the work of "
        "the operators. They come with a file of their own, the history of the discussion group"
    )
    freshness: list[SourceFreshness]
