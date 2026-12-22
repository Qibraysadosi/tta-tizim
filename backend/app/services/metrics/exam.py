"""Study groups, their students and who will be admitted to the exam (TZ 2.4, 4.7).

A group is finished when it has held all hours of the course; then a student needs a minimum of attended hours
to take the exam. Both limits are in the `exam` section of the settings.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum
from itertools import groupby

from sqlalchemy import ColumnElement, and_, func, select
from sqlalchemy.orm import Session

from app.core.clock import local_today
from app.models import Attendance, VoucherCitizen, VoucherGroup
from app.services.app_settings import AppSettings, ExamSettings
from app.services.metrics.filters import UNKNOWN, share

# People of other institutions and people who are gone from the latest voucher list are not our students.
OUR_STUDENT: ColumnElement[bool] = and_(VoucherCitizen.is_ours, VoucherCitizen.is_active)
# Hours of a student. Those collected in an earlier group stay there and do not count in the present one.
_ATTENDED = (
    select(func.coalesce(func.sum(Attendance.hours), 0))
    .where(Attendance.citizen_id == VoucherCitizen.id, Attendance.group_id == VoucherCitizen.group_id)
    .scalar_subquery()
)
_NEWEST_FIRST = VoucherGroup.starts_on.desc().nulls_last(), VoucherGroup.code

# The Uzbek order: letters of two characters come last. If the law changes the order, change it here.
# C and W occur in foreign names only.
ALPHABET = (*"abcdefghijklmnopqrstuvwxyz", "o'", "g'", "sh", "ch", "ng")
_PLACES = {letter: place for place, letter in enumerate(ALPHABET)}
_LETTER = re.compile(r"[og]'|[sc]h|ng(?!')|[a-z]")


class ExamMark(StrEnum):
    """What the attendance of a student means for the exam."""

    NOT_ADMITTED = "not_admitted"  # the group is finished, the hours are not enough
    IMPOSSIBLE = "impossible"  # they will not be enough even if no lesson is missed any more
    PACE = "pace"  # they will not be enough if the student goes on coming as rarely as so far
    GOOD = "good"


@dataclass(frozen=True, slots=True)
class GroupState:
    group_id: int
    code: str
    course_id: int | None  # None: the direction of the group is not recognised
    starts_on: date | None
    ends_on: date | None
    last_lesson_on: date | None  # None: no attendance yet
    planned_hours: Decimal
    held_hours: Decimal
    students: int
    average_attendance: float | None  # mean part of the held hours that a student attended; None: not known
    is_finished: bool
    days_left: int | None  # until `ends_on`, negative when it has passed; None: finished or no such date


@dataclass(frozen=True, slots=True)
class Student:
    citizen_id: int
    full_name: str
    group_id: int
    group_code: str
    course_id: int | None  # of the group
    last_lesson_on: date | None  # of the group
    attended_hours: Decimal
    held_hours: Decimal  # of the group
    mark: ExamMark | None  # None: there is no attendance of the group yet


@dataclass(frozen=True, slots=True)
class ExamLists:
    """Students with a problem: newest groups first, inside a group by name."""

    not_admitted: tuple[Student, ...]
    at_risk: tuple[Student, ...]  # marked `impossible` or `pace`


def group_states(
    db: Session,
    settings: AppSettings,
    course_ids: Collection[int] = (),
    *,
    is_finished: bool | None = None,
    limit: int | None = None,
    offset: int = 0,
    today: date | None = None,
) -> tuple[list[GroupState], int]:
    """A page of the groups of the chosen courses (0: not recognised), newest first, and their number."""
    conditions = _of_courses(course_ids)
    if is_finished is not None:
        finished = VoucherGroup.held_hours >= _limit(settings.exam.group_hours)
        conditions.append(finished if is_finished else ~finished)
    total = db.scalar(select(func.count()).select_from(VoucherGroup).where(*conditions)) or 0
    page = select(VoucherGroup.id).where(*conditions).order_by(*_NEWEST_FIRST).limit(limit).offset(offset)
    return _states(db, settings, today, VoucherGroup.id.in_(db.scalars(page).all())), total


def group_state(
    db: Session, settings: AppSettings, group_id: int, *, today: date | None = None
) -> GroupState | None:
    """One group, None when there is no such group."""
    return next(iter(_states(db, settings, today, VoucherGroup.id == group_id)), None)


def group_students(db: Session, settings: AppSettings, group_ids: Collection[int]) -> list[Student]:
    """Students of these groups: the newest group first, inside a group by name."""
    return _by_name(_students(db, settings, VoucherGroup.id.in_(group_ids)))


def exam_lists(
    db: Session, settings: AppSettings, course_ids: Collection[int] = (), *, recent_only: bool = False
) -> ExamLists | None:
    """Who is not admitted and who is at risk, in the groups of the chosen courses.

    `recent_only` leaves out groups without a lesson in the last `exam.recent_days` days: their exam is over,
    or they fell apart. The days are counted back from the newest lesson in the database and not from today,
    so that nobody disappears only because the attendance was not uploaded for a while.

    None as long as no attendance was imported at all: empty lists would say that everybody is fine.
    """
    lessons = _last_lessons(db)
    if not lessons:
        return None
    conditions = _of_courses(course_ids)
    if recent_only:
        since = max(lessons.values()) - timedelta(days=settings.exam.recent_days)
        recent = [group_id for group_id, day in lessons.items() if day >= since]
        conditions.append(VoucherGroup.id.in_(recent))
    students = _students(db, settings, *conditions)
    not_admitted = [student for student in students if student.mark == ExamMark.NOT_ADMITTED]
    at_risk = [student for student in students if student.mark in (ExamMark.IMPOSSIBLE, ExamMark.PACE)]
    return ExamLists(tuple(_by_name(not_admitted)), tuple(_by_name(at_risk)))


def exam_mark(attended: Decimal, held: Decimal, exam: ExamSettings) -> ExamMark:
    """The rule itself (TZ 2.4): hours of the student and of the group against the two limits."""
    group_hours, needed = _limit(exam.group_hours), _limit(exam.min_attendance_hours)
    if _is_finished(held, exam):
        return ExamMark.GOOD if attended >= needed else ExamMark.NOT_ADMITTED
    if attended + (group_hours - held) < needed:
        return ExamMark.IMPOSSIBLE
    # That is attended / held * group_hours < needed, without a division: it might round or divide by zero.
    return ExamMark.PACE if attended * group_hours < needed * held else ExamMark.GOOD


def name_order(name: str) -> list[list[int]]:
    """Sort key of a cleaned name in the order of the Uzbek alphabet, word by word."""
    return [[_PLACES[letter] for letter in _LETTER.findall(word)] for word in name.lower().split()]


def _is_finished(held: Decimal, exam: ExamSettings) -> bool:
    return held >= _limit(exam.group_hours)


def _limit(hours: float) -> Decimal:
    """A limit exactly as it was typed in the settings: as a float 119.9 is a little more than that."""
    return Decimal(str(hours))


def _last_lessons(db: Session) -> dict[int, date]:
    """The newest day of attendance of every group that has any; about the others nothing can be said.

    A lesson leaves a row even for those who were absent. A group without any row has therefore not begun, or
    its attendance was not imported; it is not a group that nobody came to.
    """
    newest = select(func.max(Attendance.day)).where(Attendance.group_id == VoucherGroup.id).scalar_subquery()
    rows = db.execute(select(VoucherGroup.id, newest)).tuples()
    return {group_id: day for group_id, day in rows if day is not None}


def _of_courses(course_ids: Collection[int]) -> list[ColumnElement[bool]]:
    return [func.coalesce(VoucherGroup.course_id, UNKNOWN).in_(course_ids)] if course_ids else []


def _states(
    db: Session, settings: AppSettings, today: date | None, *conditions: ColumnElement[bool]
) -> list[GroupState]:
    today = today or local_today()
    query = (
        select(
            VoucherGroup.id,
            VoucherGroup.code,
            VoucherGroup.course_id,
            VoucherGroup.starts_on,
            VoucherGroup.ends_on,
            VoucherGroup.planned_hours,
            VoucherGroup.held_hours,
            func.count(VoucherCitizen.id).label("students"),
            func.sum(_ATTENDED).label("attended"),
        )
        .outerjoin(VoucherCitizen, and_(VoucherCitizen.group_id == VoucherGroup.id, OUR_STUDENT))
        .where(*conditions)
        .group_by(VoucherGroup.id)
        .order_by(*_NEWEST_FIRST)
    )
    lessons = _last_lessons(db)
    states = []
    for row in db.execute(query):
        finished = _is_finished(row.held_hours, settings.exam)
        without_absences = row.held_hours * row.students if row.id in lessons else 0
        states.append(
            GroupState(
                group_id=row.id,
                code=row.code,
                course_id=row.course_id,
                starts_on=row.starts_on,
                ends_on=row.ends_on,
                last_lesson_on=lessons.get(row.id),
                planned_hours=row.planned_hours,
                held_hours=row.held_hours,
                students=row.students,
                average_attendance=share(float(row.attended), float(without_absences)),
                is_finished=finished,
                days_left=None if finished or row.ends_on is None else (row.ends_on - today).days,
            )
        )
    return states


def _students(db: Session, settings: AppSettings, *conditions: ColumnElement[bool]) -> list[Student]:
    """Students with their hours and marks, the newest groups first."""
    query = (
        select(
            VoucherCitizen.id,
            VoucherCitizen.full_name,
            VoucherCitizen.group_id,
            VoucherGroup.code,
            VoucherGroup.course_id,
            VoucherGroup.held_hours,
            _ATTENDED.label("attended"),
        )
        .join(VoucherGroup, VoucherGroup.id == VoucherCitizen.group_id)
        .where(OUR_STUDENT, *conditions)
        .order_by(*_NEWEST_FIRST, VoucherCitizen.id)
    )
    lessons = _last_lessons(db)
    return [
        Student(
            citizen_id=row.id,
            full_name=row.full_name,
            group_id=row.group_id,
            group_code=row.code,
            course_id=row.course_id,
            last_lesson_on=lessons.get(row.group_id),
            attended_hours=row.attended,
            held_hours=row.held_hours,
            mark=exam_mark(row.attended, row.held_hours, settings.exam) if row.group_id in lessons else None,
        )
        for row in db.execute(query)
    ]


def _by_name(students: list[Student]) -> list[Student]:
    """The same groups in the same order, inside each one the students in the order of the alphabet."""
    return [
        student
        for _group, members in groupby(students, key=lambda student: student.group_id)
        for student in sorted(members, key=lambda student: name_order(student.full_name))
    ]
