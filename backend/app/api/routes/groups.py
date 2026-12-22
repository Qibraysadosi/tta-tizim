"""The page "Guruhlar va davomat" (TZ 4.8, page 7)."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import Db, require
from app.api.errors import ApiError
from app.core.permissions import Permission
from app.schemas.common import PageQuery, RowId
from app.schemas.groups import (
    ExamLimits,
    GroupDetail,
    GroupPage,
    GroupProgress,
    GroupRef,
    GroupRow,
    GroupSearch,
    ProblemCounts,
    ProblemSearch,
    StudentPage,
    StudentRow,
)
from app.schemas.indicators import Named
from app.services.app_settings import load_settings
from app.services.lead_queries import course_names
from app.services.metrics.exam import (
    ExamLists,
    ExamMark,
    GroupState,
    Student,
    exam_lists,
    group_state,
    group_states,
    group_students,
)

Names = Mapping[int | None, Named]

router = APIRouter(prefix="/groups", tags=["groups"], dependencies=[Depends(require(Permission.ALL_VIEW))])


@router.get("", summary="Study groups, newest first")
def list_groups(
    db: Db, search: Annotated[GroupSearch, Query()], paging: Annotated[PageQuery, Query()]
) -> GroupPage:
    """Held hours, number of students, average attendance and how many students have a problem."""
    settings, names = load_settings(db), course_names(db)
    states = group_states(db, settings, search.course_id)
    if search.progress:
        finished = search.progress == GroupProgress.FINISHED
        states = [state for state in states if state.is_finished == finished]
    problems: defaultdict[int, list[Student]] = defaultdict(list)
    for student in _with_problem(exam_lists(db, settings, search.course_id)):
        problems[student.group_id].append(student)
    return GroupPage(
        items=[_group(state, problems[state.group_id], names) for state in states[_part(paging)]],
        total=len(states),
        page=paging.page,
        page_size=paging.page_size,
        limits=ExamLimits.model_validate(settings.exam),
    )


@router.get("/exam", summary="Students who will not be admitted to the exam, or may not be")
def list_problems(
    db: Db, search: Annotated[ProblemSearch, Query()], paging: Annotated[PageQuery, Query()]
) -> StudentPage:
    """Students of finished groups with too few hours, and those of the other groups who are at risk."""
    settings, names = load_settings(db), course_names(db)
    lists = exam_lists(db, settings, search.course_id, recent_only=not search.all_groups)
    students = [s for s in _with_problem(lists) if not search.mark or s.mark in search.mark]
    return StudentPage(
        items=[_student(student, names) for student in students[_part(paging)]],
        total=len(students),
        page=paging.page,
        page_size=paging.page_size,
        counts=_count(_with_problem(lists)) if lists else None,
        limits=ExamLimits.model_validate(settings.exam),
    )


@router.get("/{group_id}", summary="One group with its students")
def show_group(group_id: RowId, db: Db) -> GroupDetail:
    settings, names = load_settings(db), course_names(db)
    state = group_state(db, settings, group_id)
    if state is None:
        raise ApiError(404, "not_found")
    students = group_students(db, settings, group_id)
    return GroupDetail(
        group=_group(state, students, names),
        students=[_student(student, names) for student in students],
        limits=ExamLimits.model_validate(settings.exam),
    )


def _part(paging: PageQuery) -> slice:
    return slice(paging.offset, paging.offset + paging.page_size)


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
    """`students` are at least those who have a problem."""
    return GroupRow(
        id=state.group_id,
        code=state.code,
        course=names.get(state.course_id),
        starts_on=state.starts_on,
        ends_on=state.ends_on,
        planned_hours=float(state.planned_hours),
        held_hours=float(state.held_hours),
        students=state.students,
        average_attendance=state.average_attendance,
        is_finished=state.is_finished,
        days_left=state.days_left,
        last_lesson_on=state.last_lesson_on,
        problems=None if state.average_attendance is None else _count(students),
    )


def _student(student: Student, names: Names) -> StudentRow:
    return StudentRow(
        id=student.citizen_id,
        full_name=student.full_name,
        group=GroupRef(id=student.group_id, code=student.group_code),
        course=names.get(student.course_id),
        attended_hours=float(student.attended_hours),
        held_hours=float(student.held_hours),
        last_lesson_on=student.last_lesson_on,
        mark=student.mark,
    )
