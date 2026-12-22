"""Dictionaries of the settings page: courses, districts, operators, the centre, unrecognised texts (TZ 4.4).

Refusals: 404 `not_found`; 409 `spelling_taken` with the `name` of the entry that has the spelling already,
`is_active` false when it is only switched off; 422 `spelling_unreadable`.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select

from app.api.deps import Db
from app.api.routes.settings import Editing, manage_settings
from app.models import Course, District, Operator, Organization
from app.schemas.common import RowId
from app.schemas.dictionaries import (
    Assignment,
    CourseCreate,
    CourseOut,
    CourseUpdate,
    DistrictCreate,
    DistrictOut,
    DistrictUpdate,
    OperatorCreate,
    OperatorOut,
    OperatorUpdate,
    OrganizationOut,
    OrganizationUpdate,
    Unrecognized,
    UnrecognizedKind,
    UnrecognizedText,
    UnrecognizedTexts,
)
from app.schemas.indicators import Named
from app.services import dictionary_admin

router = APIRouter(prefix="/settings", tags=["settings"], dependencies=[Depends(manage_settings)])


# --- Courses and districts --------------------------------------------------------------------------------


@router.get("/courses", response_model=list[CourseOut], summary="Courses, those in use first")
def list_courses(db: Db) -> Sequence[Course]:
    order = Course.is_active.desc(), Course.sort_order, Course.name
    return db.scalars(select(Course).order_by(*order)).all()


@router.post(
    "/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED, summary="Add a course"
)
def create_course(body: CourseCreate, edit: Editing) -> Course:
    course = dictionary_admin.create_course(edit.db, body, actor=edit.actor, request=edit.request)
    edit.save()
    return course


@router.patch("/courses/{course_id}", response_model=CourseOut, summary="Change a course")
def update_course(course_id: RowId, body: CourseUpdate, edit: Editing) -> Course:
    course = dictionary_admin.update_course(edit.db, course_id, body, actor=edit.actor, request=edit.request)
    edit.save()
    return course


@router.get("/districts", response_model=list[DistrictOut], summary="Districts, those in use first")
def list_districts(db: Db) -> Sequence[District]:
    order = District.is_active.desc(), District.sort_order, District.name, District.id
    return db.scalars(select(District).order_by(*order)).all()


@router.post(
    "/districts", response_model=DistrictOut, status_code=status.HTTP_201_CREATED, summary="Add a district"
)
def create_district(body: DistrictCreate, edit: Editing) -> District:
    district = dictionary_admin.create_district(edit.db, body, actor=edit.actor, request=edit.request)
    edit.save()
    return district


@router.patch("/districts/{district_id}", response_model=DistrictOut, summary="Change a district")
def update_district(district_id: RowId, body: DistrictUpdate, edit: Editing) -> District:
    """409 `district_is_generic`: the name of an entry for a whole region has to keep its `words`."""
    district = dictionary_admin.update_district(
        edit.db, district_id, body, actor=edit.actor, request=edit.request
    )
    edit.save()
    return district


# --- Operators and the centre -----------------------------------------------------------------------------


@router.get("/operators", summary="Operators, those who work here first")
def list_operators(db: Db) -> list[OperatorOut]:
    with_account = dictionary_admin.operators_with_account(db)
    order = Operator.is_active.desc(), Operator.display_name, Operator.id
    return [_operator(row, with_account) for row in db.scalars(select(Operator).order_by(*order))]


@router.post("/operators", status_code=status.HTTP_201_CREATED, summary="Add an operator")
def create_operator(body: OperatorCreate, edit: Editing) -> OperatorOut:
    """409 `telegram_id_taken`, `telegram_username_taken`: the account belongs to the operator `name`."""
    operator = dictionary_admin.create_operator(edit.db, body, actor=edit.actor, request=edit.request)
    edit.save()
    return _operator(operator, ())


@router.patch("/operators/{operator_id}", summary="Change an operator")
def update_operator(operator_id: RowId, body: OperatorUpdate, edit: Editing) -> OperatorOut:
    """Switching an operator off (`is_active`: false) also closes the operator's account of the panel.

    Refusals as for a new operator.
    """
    operator = dictionary_admin.update_operator(
        edit.db, operator_id, body, actor=edit.actor, request=edit.request
    )
    edit.save()
    return _operator(operator, dictionary_admin.operators_with_account(edit.db))


def _operator(row: Operator, with_account: Collection[int | None]) -> OperatorOut:
    return OperatorOut.model_validate(row).model_copy(update={"has_account": row.id in with_account})


@router.get("/organizations", response_model=list[OrganizationOut], summary="Names of our own centre")
def list_organizations(db: Db) -> Sequence[Organization]:
    return db.scalars(select(Organization).order_by(Organization.id)).all()


@router.patch(
    "/organizations/{organization_id}",
    response_model=OrganizationOut,
    summary="Change the names of our centre",
)
def update_organization(organization_id: RowId, body: OrganizationUpdate, edit: Editing) -> Organization:
    """Decides which citizens of the voucher list are ours. Those who become ours by a new name get their
    group when the voucher list is uploaded again."""
    organization = dictionary_admin.update_organization(
        edit.db, organization_id, body, actor=edit.actor, request=edit.request
    )
    edit.save()
    return organization


# --- What nobody recognised -------------------------------------------------------------------------------


@router.get("/unrecognized", summary="Texts and people that the dictionaries do not know")
def list_unrecognized(db: Db, limit: Annotated[int, Query(ge=1, le=500)] = 100) -> Unrecognized:
    """The most frequent ones of each kind, at most `limit`; the others follow when these are assigned."""

    def texts(kind: UnrecognizedKind) -> UnrecognizedTexts:
        found = dictionary_admin.unrecognized(db, kind)
        items = [UnrecognizedText.model_validate(text) for text in found[:limit]]
        return UnrecognizedTexts(total=len(found), items=items)

    return Unrecognized(
        courses=texts(UnrecognizedKind.COURSE),
        districts=texts(UnrecognizedKind.DISTRICT),
        operators=texts(UnrecognizedKind.OPERATOR),
    )


@router.post("/unrecognized/assign", summary="Say what an unrecognised text means")
def assign_text(body: Assignment, edit: Editing) -> Named:
    """A text becomes a spelling of a course or a district, a person becomes an operator. Answers with the
    entry that has it now.

    404: the text is not in the list any more, or there is no such entry. 409: `spelling_taken`; `not_active`
    for an entry that is switched off; `operator_has_account` when nothing about the person can be added.
    """
    entry = dictionary_admin.assign(edit.db, body, actor=edit.actor, request=edit.request)
    edit.save()
    return Named(id=entry.id, name=entry.display_name if isinstance(entry, Operator) else entry.name)
