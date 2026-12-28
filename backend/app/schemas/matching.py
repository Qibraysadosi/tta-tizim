"""Who is in the voucher system, by the owner's rules (TZ 4.6)."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from app.models.enums import MatchFlag, MatchRule, VoucherStatus
from app.schemas.common import Page
from app.schemas.indicators import Named, NamedDistrict, Result, SearchText
from app.services.matching import NotFoundReason


class MatchSubject(StrEnum):
    """Whom the table is about."""

    LEADS = "leads"
    SHEET = "sheet"  # rows of the "Kursga yozilganlar" sheet


class MatchAnswer(StrEnum):
    FOUND = "found"
    NOT_FOUND = "not_found"
    CHECK = "check"  # found, but the rules were not sure: somebody should have a look


class MatchSearch(BaseModel):
    """What the table asks for besides the common filters."""

    subject: MatchSubject = MatchSubject.LEADS
    result: MatchAnswer | None = Field(
        default=None, description="Without a voucher list there are no answers: then nothing fits"
    )
    rule: list[MatchRule] = Field(default=[], max_length=10, description="Found by one of these rules")
    q: SearchText = Field(default="", description="As for the leads: a name, a phone number or parts of them")


class CitizenGroup(BaseModel):
    id: int
    code: str


class Citizen(BaseModel):
    """What the voucher system says about the person found."""

    full_name: str
    raw_name: str = Field(description="As written in the voucher system")
    phones: list[str]
    district: NamedDistrict | None
    raw_district: str | None
    institution: str | None
    course: Named | None
    raw_direction: str | None
    status: VoucherStatus | None
    raw_status: str | None
    added_on: date | None = Field(description="Day the person was added to the system")
    voucher_on: date | None = Field(description="Day the voucher was issued")
    group: CitizenGroup | None


class MatchOut(BaseModel):
    """The answer of the rules and what it is based on."""

    is_found: bool
    to_check: bool = Field(description="Found, but the rules were not sure: somebody should have a look")
    rule: MatchRule | None
    flags: list[MatchFlag]
    similarity: float | None = Field(description="Likeness of the closest full name, 0 to 1")
    others: int | None = Field(description="How many other people fit equally well")
    has_same_phone: bool | None
    reason: NotFoundReason | None = Field(description="Why nobody was found")
    citizen: Citizen | None


class SheetPlace(BaseModel):
    """Where to find the row in the original file."""

    sheet_name: str
    row_number: int
    note: str | None = Field(description="What the staff wrote about the voucher; the rules ignore it")


class MatchRow(BaseModel):
    id: int = Field(description="Of the lead or of the sheet row")
    received_at: datetime | None = Field(description="Only for leads")
    place: SheetPlace | None = Field(description="Only for sheet rows")
    full_name: str | None
    raw_name: str
    phones: list[str]
    courses: list[Named]
    raw_course: str | None
    match: MatchOut | None = Field(description="null: no voucher list was imported yet")


class MatchCounts(BaseModel):
    """Everybody who fits the filters and the search text, whatever `result` and `rule` say."""

    total: int
    found: int | None = Field(description="null, here and below: no voucher list was imported yet")
    not_found: int | None
    to_check: int | None = Field(description="Part of `found`: the rules were not sure")
    several: int | None = Field(
        description="Another part of `found`: several people fitted equally well. Without both parts the "
        "answers are certain"
    )
    rules: dict[MatchRule, int] | None = Field(description="Part of `found`: which rule decided")


class MatchRules(Result):
    """The settings the rules work with, so that the explanations can name them (TZ 4.6)."""

    added_since: date = Field(description="Q2 only looks at people added to the system on this day or later")
    voucher_since: date = Field(description="Q3 only looks at vouchers issued on this day or later")
    q3_enabled: bool
    q3_only_incomplete: bool = Field(
        description="true: Q3 is only for people whose surname is not written; false: for everybody whom Q1 "
        "did not find"
    )


class MatchPage(Page[MatchRow]):
    counts: MatchCounts
    rules: MatchRules
