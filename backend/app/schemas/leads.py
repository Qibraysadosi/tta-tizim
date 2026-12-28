"""Leads: one line of the list, and everything that is known about one of them (TZ 4.8, page 3).

Without the permission `phones:view` every phone number is masked ("+998 90 *** ** 67"), also inside texts.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import EventKind, LeadStatus, ParseState
from app.schemas.common import Page
from app.schemas.indicators import Named, NamedDistrict, SearchText
from app.schemas.matching import MatchOut, MatchRules


class PeriodOf(StrEnum):
    """What the days of the filter are about."""

    ARRIVAL = "arrival"
    WORK = "work"


class LeadSearch(BaseModel):
    """What the leads page asks for besides the common filters.

    The switches have three positions: `true` only these leads, `false` all others, absent both.
    """

    status: list[LeadStatus | Literal["none"]] = Field(
        default=[],
        max_length=10,
        description="Current status; `none`: without a status. Several: any of them",
    )
    q: SearchText = Field(
        default="",
        description="Words of a name in any alphabet, a part of a phone number, or both. Without the "
        "permission `phones:view` only a complete phone number is looked for",
    )
    by: PeriodOf = Field(
        default=PeriodOf.ARRIVAL,
        description="`arrival`: leads that arrived in the period. `work`: leads somebody worked on in the "
        "period; then the list is as long as `handled` on the operators page says",
    )
    neglected: bool | None = Field(
        default=None,
        description="Waits longer than the settings allow; without any work of the operators nothing fits",
    )
    duplicates: bool | None = Field(default=None, description="The person had already applied before")
    in_voucher: bool | None = Field(
        default=None, description="Found in the voucher list; without such a list nothing fits"
    )
    unrecognized: bool = Field(
        default=False, description="`true`: cards that could not be read, instead of the leads"
    )


class LeadRow(BaseModel):
    id: int
    received_at: datetime
    full_name: str | None = Field(description="Cleaned: surname, first name, patronymic. null: no name")
    excerpt: str | None = Field(description="Beginning of the card, only when it has no name")
    phone: str | None = Field(description="The primary number; as written on the card when it is not valid")
    age: int | None
    is_eligible: bool | None = Field(description="Old enough for the courses; null: the age is unknown")
    course: Named | None
    raw_course: str | None = Field(description="As written on the card")
    district: NamedDistrict | None
    raw_district: str | None
    source: Named
    status: LeadStatus | None
    operator: Named | None = Field(description="Who set the status, otherwise who answered first")
    comments: int
    is_processed: bool = Field(description="Has a reaction or a comment")
    is_neglected: bool = Field(description="Waits longer than the settings allow")
    waiting_sec: int | None = Field(
        description="Working time without any reaction or comment so far; null: there is one, or none was "
        "ever loaded and nobody can tell"
    )
    is_duplicate: bool = Field(description="The person had already applied before")
    in_voucher: bool | None = Field(description="null: no voucher list was imported, or not a lead")
    to_check: bool = Field(description="Found in the voucher list, but somebody should have a look")


class LeadLine(LeadRow):
    """A row of the list in a file: there is room for what the screen only shows on the card of the lead."""

    phones: list[str] = Field(description="All numbers, the primary one first")
    courses: list[Named] = Field(description="All that were recognised; `course` is the first of them")
    first_response_at: datetime | None


class LeadPage(Page[LeadRow]):
    as_of: datetime | None = Field(
        description="Up to this moment the answers of the operators are loaded, and waiting times are "
        "counted; null: there are none"
    )
    unknown: int = Field(
        description="With `neglected`: untouched leads that came too late for that. Nobody can tell yet "
        "whether they were answered"
    )


class LeadPhoneOut(BaseModel):
    number: str
    is_primary: bool
    is_valid: bool


class LeadEventOut(BaseModel):
    """A reaction or a comment under the lead."""

    id: int
    kind: EventKind
    at: datetime
    is_time_estimated: bool = Field(description="The source does not tell when it happened")
    status: LeadStatus | None
    emoji: str | None
    text: str | None
    operator: Named | None
    is_operator_inferred: bool = Field(description="Taken from the nearest comment, not from the source")
    author: str | None = Field(description="Name in the source, only when the operator is not known")
    removed_at: datetime | None = Field(description="The reaction was taken off and no longer counts")
    is_counted: bool = Field(description="false: work of this operator is left out of all reports")


class OtherApplication(BaseModel):
    """Another lead of the same person."""

    id: int
    received_at: datetime
    course: Named | None
    raw_course: str | None
    status: LeadStatus | None


class LeadDetail(BaseModel):
    lead: LeadRow
    raw_text: str
    parse_state: ParseState
    phones: list[LeadPhoneOut]
    extra_courses: list[Named]
    status_at: datetime | None
    responder: Named | None = Field(description="Who answered first; null: nobody yet, or not known")
    first_response_at: datetime | None
    first_response_sec: int | None
    first_response_work_sec: int | None = Field(description="The part of it that is working time")
    events: list[LeadEventOut] = Field(description="Oldest first")
    is_work_known: bool = Field(
        description="false: the answers of that time are not loaded yet, so an empty history says nothing"
    )
    other_applications: list[OtherApplication] = Field(description="Oldest first")
    match: MatchOut | None = Field(description="null: no voucher list was imported, or not a lead")
    rules: MatchRules = Field(description="The settings behind `match`")
