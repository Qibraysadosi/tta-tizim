"""The settings page: sections of the settings, and the recalculation after a change (TZ 4.8, page 12)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, Request, status
from pydantic import ValidationError
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import CurrentUser, Db, require
from app.api.errors import ApiError
from app.core.permissions import Permission
from app.db.session import get_sessionmaker
from app.models import User
from app.schemas.settings import FieldProblem, Recalculation, SectionName, SectionRefusal
from app.services import audit, recalculate
from app.services.app_settings import SECTIONS, AppSettings, load_settings, save_section
from app.services.dictionary_admin import wait_for_other_edits
from app.services.recalculate import Change

# Sections that stored results depend on. The others are read at the moment a page is shown.
EFFECTS = {
    "cards": Change.CARDS,
    "matching": Change.MATCHING,
    "status_map": Change.STATUS_MAP,
    "work": Change.WORK,
}
# Rules about several fields: code of the problem -> field to mark.
RULES = {
    "above_exact_threshold": "check_threshold",
    "ends_before_start": "end",
    "no_working_days": "days",
    "priority_incomplete": "priority",
}

manage_settings = require(Permission.SETTINGS_MANAGE)
Manager = Annotated[CurrentUser, Depends(manage_settings)]
SessionFactory = Annotated[sessionmaker[Session], Depends(get_sessionmaker)]

router = APIRouter(prefix="/settings", tags=["settings"])


@dataclass(frozen=True, slots=True)
class Edit:
    """A change on the settings page: its transaction, who makes it, and what follows."""

    db: Session
    actor: User
    request: Request
    jobs: BackgroundTasks
    sessions: sessionmaker[Session]

    def save(self) -> None:
        """Commit. What depends on the change is computed again as soon as the answer has been sent."""
        self.db.commit()
        self.jobs.add_task(recalculate.run, self.sessions)


def start_edit(
    db: Db, user: Manager, request: Request, jobs: BackgroundTasks, sessions: SessionFactory
) -> Edit:
    wait_for_other_edits(db)
    return Edit(db, user.row, request, jobs, sessions)


Editing = Annotated[Edit, Depends(start_edit)]


@router.get("", summary="All settings")
def show_settings(db: Db, _user: Manager) -> AppSettings:
    return load_settings(db)


def _section_schema() -> dict[str, Any]:
    """The body for the API description: a section may be any of the models inside `AppSettings`."""
    models = [{"$ref": f"#/components/schemas/{model.__name__}"} for model in SECTIONS.values()]
    return {"requestBody": {"content": {"application/json": {"schema": {"anyOf": models}}}}}


@router.put(
    "/{section}",
    summary="Change one section",
    openapi_extra=_section_schema(),
    responses={422: {"model": SectionRefusal, "description": "Values that do not fit"}},
)
def update_section(section: SectionName, values: dict[str, Any], edit: Editing) -> AppSettings:
    """Fields that are left out stay as they are. Answers with all sections.

    Values that do not fit give 422 `settings_invalid`; its `problems` are a list of {field, code, params},
    where `field` is the path inside the section ("layouts.0.source") and `code` the kind of the problem.
    """
    if section not in SECTIONS:
        raise ApiError(404, "not_found")
    before = getattr(load_settings(edit.db), section).model_dump(mode="json")
    try:
        after = save_section(edit.db, section, before | values, edit.actor.id).model_dump(mode="json")
    except ValidationError as error:
        raise ApiError(422, "settings_invalid", section=section, problems=_problems(error)) from error
    changes = {
        name: {"from": before[name], "to": value} for name, value in after.items() if value != before[name]
    }
    if changes:
        audit.record(
            edit.db,
            "settings_updated",
            user=edit.actor,
            request=edit.request,
            object_type="settings",
            object_id=section,
            changes=changes,
        )
        if section in EFFECTS:
            recalculate.request(edit.db, EFFECTS[section])
        edit.save()
    return load_settings(edit.db)


def _problems(error: ValidationError) -> list[FieldProblem]:
    problems = []
    for item in error.errors(include_url=False, include_input=False):
        code = item["type"]
        field = RULES.get(code) or ".".join(map(str, item["loc"]))
        limits = {name: value for name, value in item.get("ctx", {}).items() if name != "error"}
        problems.append(FieldProblem(field=field, code=code, params=limits))
    return problems


@router.get("/recalculation", summary="Are the changes in the numbers already?")
def show_recalculation(db: Db, _user: Manager) -> Recalculation:
    return Recalculation.model_validate(recalculate.read_state(db))


@router.post("/recalculate", status_code=status.HTTP_202_ACCEPTED, summary="Compute all results again")
def start_recalculation(edit: Editing) -> Recalculation:
    """For the button that appears when a recalculation has failed. Changes start one by themselves."""
    audit.record(edit.db, "recalculation_requested", user=edit.actor, request=edit.request)
    recalculate.request(edit.db, *Change)
    edit.save()
    return Recalculation.model_validate(recalculate.read_state(edit.db))
