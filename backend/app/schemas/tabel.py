"""The monthly attendance sheet on the screen, before it is downloaded as a Word file (TZ 2.7, 4.8 page 8)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field

from app.schemas.indicators import FilterIds, NamedDistrict, Result


class TabelSearch(BaseModel):
    year: int = Field(ge=2000, le=2099)
    month: int = Field(ge=1, le=12)
    district_id: FilterIds = Field(
        default=[], description="0: the district is not recognised. Absent: students of all districts"
    )


class TabelDay(Result):
    day: date
    is_weekend: bool = Field(description="Saturday or Sunday; public holidays are not known")


class TabelRow(BaseModel):
    id: int
    full_name: str
    hours: list[float | None] = Field(
        description="One for every day of the month. 0: was absent, null: had no lesson"
    )
    total: float


class Signers(Result):
    """Who signs the sheet; the names come from the settings and may be empty."""

    director_title: str
    director_name: str
    responsible_title: str
    responsible_name: str


class Tabel(BaseModel):
    year: int
    month: int
    districts: list[NamedDistrict] = Field(
        description="Those of the chosen ones that are in the dictionary. Empty without a choice, when the "
        "sheet is about everybody, but also when only 0 (not recognised) was chosen"
    )
    days: list[TabelDay]
    rows: list[TabelRow] = Field(description="Students with attendance in this month, by name")
    signers: Signers
