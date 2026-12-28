"""The page "Guruhlar va davomat" (TZ 4.8, page 7)."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import CurrentUser, Db, require
from app.api.errors import ApiError
from app.core.permissions import Permission
from app.schemas.common import PageQuery, RowId
from app.schemas.groups import (
    ExamLimits,
    GroupCounts,
    GroupDetail,
    GroupPage,
    GroupRef,
    GroupRow,
    GroupSearch,
    ProblemCounts,
    ProblemSearch,
    StudentPage,
    StudentRow,
)
from app.schemas.indicators import Named
from app.services.app_settings import ExamSettings, load_settings
from app.services.lead_queries import course_names
from app.services.metrics.exam import (
    ExamLists,
    ExamMark,
    GroupState,
    Student,
    exam_lists,
    group_counts,
    group_state,
    group_states,
    group_students,
)
from app.services.normalize import mask_phone

Names = Mapping[int | None, Named]

_viewer = require(Permission.ALL_VIEW)
Viewer = Annotated[CurrentUser, Depends(_viewer)]

router = APIRouter(prefix="/groups", tags=["groups"], dependencies=[Depends(_viewer)])


@router.get("", summary="Study groups, those that end soonest first")
def list_groups(
    db: Db, search: Annotated[GroupSearch, Query()], paging: Annotated[PageQuery, Query()]
) -> GroupPage:
    """Held hours, number of students, average attendance and how many students have a problem."""
    settings, names = load_settings(db), course_names(db)
    states, total = group_states(
        db,
        settings,
        search.course_id,
        progress=search.progress,
        limit=paging.page_size,
        offset=paging.offset,
    )
    students: defaultdict[int, list[Student]] = defaultdict(list)
    for student in group_students(db, settings, [state.group_id for state in states]):
        students[student.group_id].append(student)
    return GroupPage(
        items=[_group(state, students[state.group_id], names) for state in states],
        total=total,
        page=paging.page,
        page_size=paging.page_size,
        counts=GroupCounts(**group_counts(db, settings, search.course_id)),
        limits=ExamLimits.model_validate(settings.exam),
    )


@router.get("/exam", summary="Students who will not be admitted to the exam, or may not be")
def list_problems(
    db: Db, user: Viewer, search: Annotated[ProblemSearch, Query()], paging: Annotated[PageQuery, Query()]
) -> StudentPage:
    """Students of finished groups with too few hours, and those of the other groups who are at risk."""
    settings, names, full_phones = load_settings(db), course_names(db), user.can(Permission.PHONES_VIEW)
    lists = exam_lists(db, settings, search.course_id, recent_only=not search.all_groups)
    students = [s for s in _with_problem(lists) if not search.mark or s.mark in search.mark]
    return StudentPage(
        items=[
            _student(student, names, settings.exam, full_phones=full_phones)
            for student in students[paging.offset : paging.offset + paging.page_size]
        ],
        total=len(students),
        page=paging.page,
        page_size=paging.page_size,
        counts=_count(_with_problem(lists)) if lists else None,
        limits=ExamLimits.model_validate(settings.exam),
    )


@router.get("/{group_id}", summary="One group with its students")
def show_group(group_id: RowId, db: Db, user: Viewer) -> GroupDetail:
    settings, names, full_phones = load_settings(db), course_names(db), user.can(Permission.PHONES_VIEW)
    state = group_state(db, settings, group_id)
    if state is None:
        raise ApiError(404, "not_found")
    students = group_students(db, settings, [group_id])
    return GroupDetail(
        group=_group(state, students, names),
        students=[_student(student, names, settings.exam, full_phones=full_phones) for student in students],
        limits=ExamLimits.model_validate(settings.exam),
    )


def _with_problem(lists: ExamLists | None) -> list[Student]:
    return [*lists.not_admitted, *lists.at_risk] if lists else []


def _count(students: Iterable[Student]) -> ProblemCounts:
    marks = Counter(student.mark for student in students)
    return ProblemCounts(
        not_admitted=marks[ExamMark.NOT_ADMITTED],
        impossible=marks[ExamMark.IMPOSSIBLE],
        pace=marks[ExamMark.PACE],
    )


def _group(state: GroupState, students: Iterable[Student], names: Names) -> GroupRow:
    return GroupRow(
        id=state.group_id,
        code=state.code,
        course=names.get(state.course_id),
        starts_on=state.starts_on,
        ends_on=state.ends_on,
        planned_hours=float(state.planned_hours),
        held_hours=_number(state.held_hours),
        students=state.students,
        average_attendance=state.average_attendance,
        is_finished=state.is_finished,
        days_left=state.days_left,
        last_lesson_on=state.last_lesson_on,
        problems=None if state.average_attendance is None else _count(students),
    )


def _number(hours: Decimal | None) -> float | None:
    return None if hours is None else float(hours)


def _student(student: Student, names: Names, exam: ExamSettings, *, full_phones: bool) -> StudentRow:
    hours = student.hours(exam)
    return StudentRow(
        id=student.citizen_id,
        full_name=student.full_name,
        phones=[number if full_phones else mask_phone(number) for number in student.phones],
        group=GroupRef(id=student.group_id, code=student.group_code),
        course=names.get(student.course_id),
        held_hours=_number(student.held_hours),
        last_lesson_on=student.last_lesson_on,
        attended_hours=_number(hours.attended if hours else None),
        attendance=hours.share if hours else None,
        left_hours=_number(hours.left if hours else None),
        missing_hours=_number(hours.missing if hours else None),
        reachable_hours=_number(hours.reachable if hours else None),
        projected_hours=_number(hours.projected if hours else None),
        mark=student.mark,
    )
