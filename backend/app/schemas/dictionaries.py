"""Courses, districts, operators and the names of the centre, as the settings page edits them (TZ 4.4, 4.8).

In a change (`…Update`) only the fields that are sent count, and null means "leave as it is", except for the
Telegram account of an operator, which null removes. A list of spellings is always sent complete.
"""

from __future__ import annotations

import re
from datetime import date
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, computed_field

from app.schemas.common import PLAIN_TEXT, RowId
from app.schemas.indicators import Result
from app.schemas.users import TelegramId
from app.services.dictionaries import GENERIC_MARK, clean_username

MAX_SPELLING = 255  # characters, as long as the course and district texts of a lead

USERNAME = re.compile(r"[a-z0-9_]{3,32}")


def _text(max_length: int, min_length: int = 1) -> StringConstraints:
    return StringConstraints(
        strip_whitespace=True, min_length=min_length, max_length=max_length, pattern=PLAIN_TEXT
    )


def _username(raw: str) -> str:
    """ "@Aziza_call" and "https://t.me/aziza_call" are the same account."""
    username = clean_username(raw)
    if not USERNAME.fullmatch(username):
        raise ValueError("not a Telegram username")
    return username


Name = Annotated[str, _text(120)]
CyrillicName = Annotated[str, _text(120, min_length=0)]
Spellings = Annotated[
    list[Annotated[str, _text(MAX_SPELLING)]],
    Field(max_length=500),
    AfterValidator(lambda texts: list(dict.fromkeys(texts))),
]
Order = Annotated[int, Field(ge=0, le=1_000_000)]
Username = Annotated[str, _text(100), AfterValidator(_username)]


class Input(BaseModel):
    """Refuses unknown fields: a misspelt one would otherwise change nothing and be answered with 200."""

    model_config = ConfigDict(extra="forbid")


# --- Courses and districts --------------------------------------------------------------------------------


class CourseCreate(Input):
    name: Name
    aliases: Spellings = []
    sort_order: Order | None = Field(default=None, description="Left out: after all others")
    is_active: bool = True


class CourseUpdate(Input):
    name: Name | None = Field(default=None, description="The former name stays among the spellings")
    aliases: Spellings | None = None
    sort_order: Order | None = None
    is_active: bool | None = None


class CourseOut(Result):
    id: int
    name: str
    aliases: list[str] = Field(description="Other spellings by which it is recognised")
    sort_order: int
    is_active: bool = Field(description="false: new data does not get it any more, old data keeps it")


class DistrictCreate(CourseCreate):
    name_cyr: CyrillicName = ""
    region: Name


class DistrictUpdate(CourseUpdate):
    name_cyr: CyrillicName | None = None
    region: Name | None = None


class DistrictOut(CourseOut):
    name_cyr: str
    region: str

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_generic(self) -> bool:
        """Stands for a whole region; its name must keep the words "tuman ko'rsatilmagan"."""
        return GENERIC_MARK in self.name


# --- Operators and the centre -----------------------------------------------------------------------------


class OperatorCreate(Input):
    display_name: Name
    telegram_username: Username | None = None
    telegram_id: TelegramId | None = None
    aliases: Spellings = []
    counts_in_reports: bool = True
    is_active: bool = True


class OperatorUpdate(Input):
    display_name: Name | None = Field(default=None, description="The former name stays among the spellings")
    telegram_username: Username | None = None
    telegram_id: TelegramId | None = None
    aliases: Spellings | None = None
    counts_in_reports: bool | None = None
    is_active: bool | None = None


class OperatorOut(Result):
    id: int
    display_name: str
    telegram_username: str | None
    telegram_id: int | None
    aliases: list[str] = Field(description="Other names in Telegram")
    counts_in_reports: bool = Field(description="false: this work is left out of every number")
    is_active: bool = Field(description="false: does not work here any more")
    has_account: bool = Field(
        default=False,
        description="Can sign in to the panel as an operator. Switching the operator off closes the account",
    )


class OrganizationUpdate(Input):
    name: Annotated[str, _text(255)] | None = None
    short_name: Annotated[str, _text(50)] | None = None
    aliases: Spellings | None = None


class OrganizationOut(Result):
    """Citizens whose institution has one of these names in it are ours."""

    id: int
    name: str
    short_name: str
    aliases: list[str]


# --- What nobody recognised -------------------------------------------------------------------------------


class UnrecognizedKind(StrEnum):
    COURSE = "course"
    DISTRICT = "district"
    OPERATOR = "operator"


class UnrecognizedText(Result):
    key: str = Field(description="For POST /api/settings/unrecognized/assign")
    text: str = Field(description="One of its spellings, the latest; phone numbers are left out")
    count: int = Field(description="Leads, rows of files or events that have it")
    last_day: date = Field(description="When a lead or an event last had it, or a file with it was loaded")


class UnrecognizedTexts(BaseModel):
    total: int
    items: list[UnrecognizedText] = Field(description="The most frequent first")


class Unrecognized(BaseModel):
    """Texts that the dictionaries do not know, whatever is switched off by now not included.

    They disappear as soon as they are assigned, also before the numbers are computed again.
    """

    courses: UnrecognizedTexts
    districts: UnrecognizedTexts
    operators: UnrecognizedTexts = Field(description="People who set reactions or wrote comments")


Key = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{16}$")]


class AssignText(Input):
    """The text becomes one more spelling of a course or a district."""

    kind: Literal[UnrecognizedKind.COURSE, UnrecognizedKind.DISTRICT]
    key: Key
    target_id: RowId


class AssignOperator(Input):
    """The Telegram account becomes that of an operator, or a new operator is made from it."""

    kind: Literal[UnrecognizedKind.OPERATOR]
    key: Key
    target_id: RowId | None = Field(default=None, description="null: a new operator")
    display_name: Name | None = Field(default=None, description="Of the new one; left out: as in the list")


Assignment = Annotated[AssignText | AssignOperator, Field(discriminator="kind")]
