"""Bodies of the ingest API (TZ 4.9, appendix D); docs/API.md explains them to the authors of bots.

Every record is checked on its own. A wrong one becomes a `Wrong` in the same place of the list, so that it
can be reported without rejecting the others.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, TypeVar

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    PlainValidator,
    StringConstraints,
    TypeAdapter,
    ValidationError,
    ValidationInfo,
    field_validator,
)
from pydantic_core import PydanticCustomError, PydanticKnownError

from app.core.clock import utc_now
from app.models.enums import EventKind, SourceCode
from app.services.leads_card import MAX_TEXT

MAX_RECORDS = 200  # in one request
MAX_PHONES = 10
EARLIEST = datetime(2000, 1, 1, tzinfo=UTC)  # like `Day`: no page can show anything older
CLOCK_DRIFT = timedelta(minutes=10)  # the clock of the sender may be a little ahead of ours


def _believable(moment: datetime) -> datetime:
    """Refuse a time that only a wrong clock can give: the lead would count on a day that has nothing to do
    with it."""
    if moment < EARLIEST:
        raise PydanticCustomError("time_too_early", "the time is before the year 2000")
    if moment > utc_now() + CLOCK_DRIFT:
        raise PydanticCustomError("time_in_future", "the time is in the future")
    return moment


# Lengths are those of the database columns. Every text needs one: without it pydantic lets halves of
# characters ("\ud83d") through, and no database can store them.
_WITHOUT_SPACES = r"^[^\s\x00-\x1f\x7f]+$"
LeadId = Annotated[str, StringConstraints(min_length=1, max_length=120, pattern=_WITHOUT_SPACES)]
# 20 less than the column: services/ingest.py adds the time to the ids of earlier reactions.
EventId = Annotated[str, StringConstraints(min_length=1, max_length=140, pattern=_WITHOUT_SPACES)]
Moment = Annotated[AwareDatetime, AfterValidator(_believable)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=MAX_TEXT)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]
PhoneText = Annotated[str, StringConstraints(max_length=120)]
# Not a status code such as "keladi": which emoji means what is decided in the settings of the panel.
Emoji = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=32, pattern=r"^[^\p{L}\p{N}\p{Cc}\s]*$")
]
Actor = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]


class _Record(BaseModel):
    """`null` and an empty text mean the same as a field that is left out."""

    # A misspelt field is an error: if it was ignored, data would get lost and nobody would notice.
    model_config = ConfigDict(extra="forbid")


class LeadRecord(_Record):
    """A lead. What the other fields leave out is read from `raw_text`."""

    external_id: LeadId = Field(description="tg:<channel>:<post> for a post of the leads channel")
    received_at: Moment
    source: SourceCode | None = None
    raw_text: Text | None = Field(default=None, description="The card, word for word")
    full_name: ShortText | None = None
    phones: list[PhoneText] | None = Field(default=None, max_length=MAX_PHONES)
    age: int | None = None
    district: ShortText | None = None
    course: ShortText | None = None


class EventRecord(_Record):
    """What an operator did with a lead: a reaction, whose emoji stands for a status, or a comment."""

    external_id: EventId = Field(description="Of a comment: tg:<group>:<message>")
    lead_external_id: LeadId
    occurred_at: Moment
    kind: EventKind
    emoji: Emoji | None = Field(default=None, validate_default=True, description="Only of a reaction")
    actor: Actor | None = Field(default=None, description="@username, Telegram id or displayed name")
    text: Text | None = Field(default=None, validate_default=True, description="Only of a comment")

    @field_validator("emoji", "text")
    @classmethod
    def _fits_the_kind(cls, value: str | None, info: ValidationInfo) -> str | None:
        kind = info.data.get("kind")  # absent when it is wrong itself
        if kind is not None:
            is_needed = info.field_name == ("emoji" if kind == EventKind.REACTION else "text")
            if is_needed and not value:
                raise PydanticKnownError("missing")
            if value and not is_needed:
                raise PydanticKnownError("none_required")
        return value


@dataclass(frozen=True, slots=True)
class Wrong:
    """A record that is not accepted: why, and because of which field. Never quotes a name or a phone."""

    external_id: str | None
    code: str
    field: str | None = None


# What pydantic calls the errors -> codes of the API. Everything else is `invalid`: a wrong type or format.
_CODES = {
    "missing": "required",
    "string_too_short": "required",
    "string_too_long": "too_long",
    "too_long": "too_long",
    "enum": "unknown_value",
    "extra_forbidden": "unknown_field",
    "none_required": "not_allowed",
    "timezone_aware": "time_without_zone",
    "time_too_early": "time_too_early",
    "time_in_future": "time_in_future",
}
_any_id: TypeAdapter[str] = TypeAdapter(EventId)
R = TypeVar("R", bound=_Record)


def _on_its_own(model: type[R]) -> PlainValidator:
    """Validator of one element of a list: it never fails, a wrong record becomes a `Wrong`."""

    def check(value: Any) -> R | Wrong:
        try:
            return model.model_validate(value)
        except ValidationError as error:
            first = error.errors(include_url=False, include_context=False, include_input=False)[0]
            place = ".".join(map(str, first["loc"]))
            return Wrong(_usable_id(value), _CODES.get(first["type"], "invalid"), place or None)

    return PlainValidator(check, json_schema_input_type=model)


def _usable_id(record: Any) -> str | None:
    """The id of a wrong record, unless the id is what is wrong with it."""
    try:
        return _any_id.validate_python(record["external_id"])
    except (LookupError, TypeError, ValidationError):
        return None


# The lists hold `LeadRecord | Wrong` and `EventRecord | Wrong`. They are declared as `Any`, because otherwise
# `Wrong` would show up in the description of the API.
class LeadsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    leads: list[Annotated[Any, _on_its_own(LeadRecord)]] = Field(max_length=MAX_RECORDS)


class EventsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[Annotated[Any, _on_its_own(EventRecord)]] = Field(max_length=MAX_RECORDS)


class RecordError(BaseModel):
    index: int = Field(description="Place in the request, counted from 0")
    external_id: str | None = Field(description="null: the id is missing or wrong itself")
    code: str
    field: str | None = Field(description="null: the record as a whole")


class IngestResult(BaseModel):
    """`accepted`, `repeated` and `failed` together are all records of the request."""

    accepted: int = Field(description="Stored: new, or different from what was sent under this id before")
    repeated: int = Field(description="Skipped: the same is stored already")
    failed: int
    errors: list[RecordError] = Field(description="One for every failed record, in their order")
