"""The settings page: refused values of a section, and the recalculation that follows a change (TZ 4.8)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import Path
from pydantic import BaseModel, Field

from app.api.errors import InputProblem
from app.schemas.indicators import Result
from app.services.app_settings import SECTIONS
from app.services.recalculate import Change, Status

# A name that is not in the list gets the answer 404.
SectionName = Annotated[
    str, Path(description="A field of `AppSettings`", json_schema_extra={"enum": list(SECTIONS)})
]


class FieldProblem(BaseModel):
    """Why one value was refused; for the text next to its field."""

    field: str = Field(description='Path inside the section: "layouts.0.source"; "" for all of it')
    code: str = Field(description="Type of a pydantic error (`greater_than_equal`), or a rule of a section")
    params: dict[str, Any] = Field(description='Limits of the value: `{"ge": 0.85}`')


class SectionProblems(BaseModel):
    section: str
    problems: list[FieldProblem]


class SectionReason(BaseModel):
    code: Literal["settings_invalid"]
    params: SectionProblems


class SectionRefusal(BaseModel):
    """Values of a section that were not stored."""

    detail: SectionReason | list[InputProblem]


class Recalculation(Result):
    """Are the changes of the settings already in the numbers?

    `waiting` and `running`: "qayta hisoblanmoqda", ask again in a few seconds. `failed`: the pages show the
    numbers from before the changes; offer to start again (POST /api/settings/recalculate).
    """

    status: Status
    changes: list[Change] = Field(description="What was changed and is not in the numbers yet")
    started_at: datetime | None = Field(description="When the current or the last run began")
    finished_at: datetime | None = Field(description="When a run last ended well; null: never")
    error: str | None = Field(description="Only when failed: `interrupted` by a restart, or `internal`")
