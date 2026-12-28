"""Owner-editable business settings, stored section by section in the `settings` table.

Every section is a pydantic model with sensible defaults, so an empty table behaves exactly like the
documented defaults and an invalid value can never be saved.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from datetime import date, time
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from pydantic_core import InitErrorDetails, PydanticCustomError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Setting
from app.models.enums import LeadStatus
from app.services.leads_card import CardFormats

# "1️⃣" is a digit in a key cap, and that is an emoji.
_KEY_CAP = re.compile("[0-9#*]\ufe0f?\u20e3")


def _is_no_emoji(char: str) -> bool:
    return char.isalnum() or unicodedata.category(char) == "Cc"


def _is_emoji(text: str) -> bool:
    return bool(text.strip()) and len(text) <= 32 and not any(map(_is_no_emoji, _KEY_CAP.sub("", text)))


class Section(BaseModel):
    """Rules that pydantic does not know raise `PydanticCustomError`: its type is the code of the text that
    the settings page shows beside the field.
    """

    model_config = ConfigDict(extra="forbid")


class StatusMapSettings(Section):
    """Which reaction means which call result."""

    reactions: dict[str, LeadStatus] = Field(
        default_factory=lambda: {
            "🆒": LeadStatus.KOTARMADI,
            "👍": LeadStatus.KELADI,
            "👎": LeadStatus.RAD_ETDI,
            "💔": LeadStatus.RAQAM_YOQ,
            "🤝": LeadStatus.OYLAYAPTI,
            "🤔": LeadStatus.OYLAYAPTI,
        }
    )
    # When a lead has several reactions and their times are unknown, the first status here wins.
    priority: list[LeadStatus] = Field(
        default_factory=lambda: [
            LeadStatus.KELADI,
            LeadStatus.RAD_ETDI,
            LeadStatus.OYLAYAPTI,
            LeadStatus.RAQAM_YOQ,
            LeadStatus.KOTARMADI,
        ]
    )

    @field_validator("reactions")
    @classmethod
    def _reactions_are_emoji(cls, reactions: dict[str, LeadStatus]) -> dict[str, LeadStatus]:
        # Imported here: that module needs the settings itself, and there must be one rule for "the same
        # emoji".
        from app.services.leads_writer import emoji_key

        # Letters are no reaction: with a word such as "custom" the owner would wait for a status in vain.
        if not all(map(_is_emoji, reactions)):
            raise PydanticCustomError("not_an_emoji", "every reaction must be an emoji")
        # Skin tones are dropped when a reaction is read. With two statuses for one thumb the last would win.
        if len({emoji_key(emoji) for emoji in reactions}) < len(reactions):
            raise PydanticCustomError("same_emoji_twice", "an emoji may stand there only once")
        return reactions

    @model_validator(mode="after")
    def _priority_is_complete(self) -> StatusMapSettings:
        if sorted(self.priority) != sorted(LeadStatus):
            raise PydanticCustomError("priority_incomplete", "priority must list every status exactly once")
        return self


# A year outside of these is a slip of the finger: with 0026 the rule takes everybody, with 2206 nobody.
FIRST_DAY, LAST_DAY = date(2020, 1, 1), date(2099, 12, 31)


class MatchingSettings(Section):
    """Parameters of the owner's rules Q1-Q3 (TZ 4.6)."""

    # D1: Q2 only looks at citizens added on or after this day. D2: Q3 at vouchers issued since this one.
    added_since: date = Field(default=date(2026, 8, 1), ge=FIRST_DAY, le=LAST_DAY)
    voucher_since: date = Field(default=date(2026, 7, 15), ge=FIRST_DAY, le=LAST_DAY)
    q3_enabled: bool = True
    # False: Q3 also covers full-name leads that Q1 did not find (marked for checking, see QARORLAR.md).
    q3_only_incomplete: bool = False
    all_institutions: bool = False
    # Below 0.85 `name_similarity` already means different people, so the owner cannot go lower.
    exact_threshold: float = Field(default=0.95, ge=0.85, le=1)
    check_threshold: float = Field(default=0.88, ge=0.85, le=1)

    @model_validator(mode="after")
    def _ordered(self) -> MatchingSettings:
        if self.check_threshold > self.exact_threshold:
            raise PydanticCustomError(
                "above_exact_threshold", "check_threshold must not exceed exact_threshold"
            )
        return self


class WorkSchedule(Section):
    """Call-centre working hours in Tashkent time; Monday is 0."""

    days: list[Annotated[int, Field(ge=0, le=6)]] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5])
    start: time = time(9, 0)
    end: time = time(18, 0)

    @model_validator(mode="after")
    def _valid(self) -> WorkSchedule:
        if not self.days:
            raise PydanticCustomError("no_working_days", "at least one working day is required")
        # A time with a zone ("09:00Z") cannot be compared with one that has none; it is always Tashkent's.
        self.start, self.end = self.start.replace(tzinfo=None), self.end.replace(tzinfo=None)
        if self.start >= self.end:
            raise PydanticCustomError("ends_before_start", "work must start before it ends")
        self.days = sorted(set(self.days))
        return self


class LeadSettings(Section):
    neglect_hours: float = Field(default=3, gt=0, le=240)  # working hours without any reaction or comment
    min_age: int = Field(default=17, ge=0, le=100)


class ExamSettings(Section):
    group_hours: float = Field(default=120, gt=0, le=9999)  # as much as the hours of a group can hold
    min_attendance_hours: float = Field(default=60, gt=0, le=9999)
    # Students of groups that had no lesson for longer than this leave the home page and the warnings.
    recent_days: int = Field(default=30, ge=1, le=3660)


class TabelSettings(Section):
    """Signatures printed on the monthly attendance sheet."""

    director_title: str = Field(default="Direktor", max_length=200)
    director_name: str = Field(default="M. K. Karimbekova", max_length=200)
    responsible_title: str = Field(default="Mas'ul xodim", max_length=200)
    responsible_name: str = Field(default="", max_length=200)

    @field_validator("*")
    @classmethod
    def _without_invisible_characters(cls, text: str) -> str:
        # Word puts a control character on the clipboard for a line break, and a document that has one in it
        # does not open. Of all spaces only the non-breaking one of "M. K." stays what it is.
        visible = "".join(char for char in text if char.isprintable() or char.isspace())
        return re.sub(r"[^\S\u00a0]+", " ", visible).strip()


class FreshnessSettings(Section):
    """After how many days without a new import a data source is shown as outdated."""

    # Every page asks for the age of the data: a number too large for `timedelta` would stop all of them.
    telegram_days: int = Field(default=2, ge=1, le=3660)
    sheet_days: int = Field(default=7, ge=1, le=3660)
    voucher_days: int = Field(default=7, ge=1, le=3660)
    attendance_days: int = Field(default=7, ge=1, le=3660)
    ads_days: int = Field(default=3, ge=1, le=3660)


class AppSettings(BaseModel):
    """All sections together, as used by the services."""

    status_map: StatusMapSettings = Field(default_factory=StatusMapSettings)
    matching: MatchingSettings = Field(default_factory=MatchingSettings)
    work: WorkSchedule = Field(default_factory=WorkSchedule)
    leads: LeadSettings = Field(default_factory=LeadSettings)
    cards: CardFormats = Field(default_factory=CardFormats)  # words by which lead cards are read (TZ 2.1)
    exam: ExamSettings = Field(default_factory=ExamSettings)
    tabel: TabelSettings = Field(default_factory=TabelSettings)
    freshness: FreshnessSettings = Field(default_factory=FreshnessSettings)


SECTIONS: dict[str, type[BaseModel]] = {
    "status_map": StatusMapSettings,
    "matching": MatchingSettings,
    "work": WorkSchedule,
    "leads": LeadSettings,
    "cards": CardFormats,
    "exam": ExamSettings,
    "tabel": TabelSettings,
    "freshness": FreshnessSettings,
}


def load_settings(db: Session) -> AppSettings:
    """Stored sections over the defaults. Options that a newer version no longer knows are ignored."""
    stored = {
        row.key: {name: value for name, value in row.value.items() if name in SECTIONS[row.key].model_fields}
        for row in db.scalars(select(Setting))
        if row.key in SECTIONS
    }
    return AppSettings.model_validate(stored)


def save_section(db: Session, key: str, value: dict[str, Any], user_id: int | None = None) -> BaseModel:
    """Validate and store one section (the caller commits). Raises KeyError / ValidationError."""
    section = SECTIONS[key].model_validate(value)
    stored = section.model_dump(mode="json")
    refusal = PydanticCustomError("invisible_character", "PostgreSQL cannot store the character U+0000")
    if problems := [
        InitErrorDetails(type=refusal, loc=place, input=text)
        for place, text in _texts(stored)
        if "\0" in text
    ]:
        raise ValidationError.from_exception_data(key, problems)
    row = db.get(Setting, key)
    if row is None:
        row = Setting(key=key)
        db.add(row)
    row.value = stored
    row.updated_by_id = user_id
    return section


def _texts(value: Any, place: tuple[str | int, ...] = ()) -> Iterator[tuple[tuple[str | int, ...], str]]:
    """Every text inside a section, keys included, with the path of its field."""
    if isinstance(value, str):
        yield place, value
    elif isinstance(value, dict):
        for name, item in value.items():
            yield from _texts(name, place)
            yield from _texts(item, (*place, name))
    elif isinstance(value, list):
        for position, item in enumerate(value):
            yield from _texts(item, (*place, position))
