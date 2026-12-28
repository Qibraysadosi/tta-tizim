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
from typing import Any

from sqlalchemy import ColumnElement, Row, and_, case, exists, func, not_, select
from sqlalchemy.orm import InstrumentedAttribute, Session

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
# Neither hours nor lessons: the group has not begun, or its attendance was never uploaded. Which of the two,
# the database cannot tell, so nothing is said about the group ("0 of 120 hours" would be a guess).
_IS_UNKNOWN: ColumnElement[bool] = and_(
    VoucherGroup.held_hours == 0, ~exists().where(Attendance.group_id == VoucherGroup.id)
)
# A group whose last day was longer ago has fallen apart or its attendance is incomplete: nobody waits for it.
OVERDUE = timedelta(days=14)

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


class GroupProgress(StrEnum):
    ACTIVE = "active"
    FINISHED = "finished"  # has held all hours of the course
    UNKNOWN = "unknown"  # there is no attendance of the group


@dataclass(frozen=True, slots=True)
class GroupState:
    group_id: int
    code: str
    course_id: int | None  # None: the direction of the group is not recognised
    starts_on: date | None
    ends_on: date | None
    last_lesson_on: date | None  # None: no attendance yet
    planned_hours: Decimal
    held_hours: Decimal | None  # None: there is no attendance of the group, see `GroupProgress.UNKNOWN`
    students: int
    average_attendance: float | None  # mean part of the held hours that a student attended; None: not known
    is_finished: bool | None  # None together with `held_hours`
    days_left: int | None  # until `ends_on`, negative when it has passed; None: finished or no such date


@dataclass(frozen=True, slots=True)
class Student:
    citizen_id: int
    full_name: str
    phones: tuple[str, ...]  # whole numbers: whoever shows them has to ask who is looking
    group_id: int
    group_code: str
    course_id: int | None  # of the group
    last_lesson_on: date | None  # of the group
    held_hours: Decimal | None  # of the group, like there
    attended: Decimal | None  # None: there is no attendance of the group yet
    mark: ExamMark | None  # None together with `attended`

    def hours(self, exam: ExamSettings) -> StudentHours | None:
        """For those who are shown: the lists are much longer than a page of them."""
        if self.attended is None or self.held_hours is None:
            return None
        return StudentHours.of(self.attended, self.held_hours, exam)


@dataclass(frozen=True, slots=True)
class StudentHours:
    """Hours of a student, and what they can still become (docs/KORSATKICHLAR.md, «Xavf ostidagilar»)."""

    attended: Decimal
    share: float | None  # of the hours that the group has held; None: no lesson was held
    left: Decimal  # lessons that the group still has before it
    missing: Decimal  # until the minimum for the exam; 0 when it is reached
    reachable: Decimal  # if no lesson is missed any more
    projected: Decimal | None  # if the student goes on coming as rarely as so far; None like `share`

    @classmethod
    def of(cls, attended: Decimal, held: Decimal, exam: ExamSettings) -> StudentHours:
        left = max(_limit(exam.group_hours) - held, Decimal(0))
        return cls(
            attended=attended,
            share=share(float(attended), float(held)),
            left=left,
            missing=max(_limit(exam.min_attendance_hours) - attended, Decimal(0)),
            reachable=attended + left,
            projected=attended + attended * left / held if held else None,
        )


@dataclass(frozen=True, slots=True)
class ExamLists:
    """Students with a problem: the groups in the order of `group_states`, inside a group by name."""

    not_admitted: tuple[Student, ...]
    at_risk: tuple[Student, ...]  # marked `impossible` or `pace`


def group_states(
    db: Session,
    settings: AppSettings,
    course_ids: Collection[int] = (),
    *,
    progress: GroupProgress | None = None,
    limit: int | None = None,
    offset: int = 0,
    today: date | None = None,
) -> tuple[list[GroupState], int]:
    """A page of the groups of the chosen courses (0: not recognised), and their number.

    First come the groups that run now, the one that ends soonest on top: there the time to do something runs
    out. Then those that should have ended long ago, those without attendance, and the finished ones.
    """
    today = today or local_today()
    conditions = _of_courses(course_ids)
    if progress is not None:
        conditions.append(_progress(settings.exam)[progress])
    total = db.scalar(select(func.count()).select_from(VoucherGroup).where(*conditions)) or 0
    order = _order(settings.exam, today)
    page = select(VoucherGroup.id).where(*conditions).order_by(*order).limit(limit).offset(offset)
    return _states(db, settings, today, VoucherGroup.id.in_(db.scalars(page).all())), total


def group_counts(
    db: Session, settings: AppSettings, course_ids: Collection[int] = ()
) -> dict[GroupProgress, int]:
    """How many groups of the chosen courses there are of each kind."""
    counters = [
        func.count().filter(condition).label(progress)
        for progress, condition in _progress(settings.exam).items()
    ]
    row = db.execute(select(*counters).select_from(VoucherGroup).where(*_of_courses(course_ids))).one()
    return {progress: getattr(row, progress) for progress in GroupProgress}


def group_state(
    db: Session, settings: AppSettings, group_id: int, *, today: date | None = None
) -> GroupState | None:
    """One group, None when there is no such group."""
    return next(iter(_states(db, settings, today, VoucherGroup.id == group_id)), None)


def group_students(db: Session, settings: AppSettings, group_ids: Collection[int]) -> list[Student]:
    """Students of these groups: the groups in the order of `group_states`, inside a group by name."""
    return _by_name(_students(db, settings, local_today(), VoucherGroup.id.in_(group_ids)))


def exam_lists(
    db: Session,
    settings: AppSettings,
    course_ids: Collection[int] = (),
    *,
    recent_only: bool = False,
    today: date | None = None,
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
    students = _students(db, settings, today or local_today(), *conditions)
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


def _has_all_hours(exam: ExamSettings) -> ColumnElement[bool]:
    """The same for a query."""
    return VoucherGroup.held_hours >= _limit(exam.group_hours)


def _progress(exam: ExamSettings) -> dict[GroupProgress, ColumnElement[bool]]:
    finished = _has_all_hours(exam)
    return {
        GroupProgress.ACTIVE: and_(not_(finished), not_(_IS_UNKNOWN)),
        GroupProgress.FINISHED: finished,
        GroupProgress.UNKNOWN: _IS_UNKNOWN,
    }


def _order(exam: ExamSettings, today: date) -> tuple[ColumnElement[Any] | InstrumentedAttribute[Any], ...]:
    """The order of the groups in every list, see `group_states`."""
    running, overdue, unknown, finished = range(4)
    place = case(
        (_has_all_hours(exam), finished),
        (_IS_UNKNOWN, unknown),
        (VoucherGroup.ends_on < today - OVERDUE, overdue),
        else_=running,
    )
    return (
        place,
        case((place == running, VoucherGroup.ends_on)).asc().nulls_last(),
        case((place == running, VoucherGroup.held_hours)).desc().nulls_last(),  # the date is not known
        case((place == overdue, VoucherGroup.ends_on)).desc().nulls_last(),
        VoucherGroup.starts_on.desc().nulls_last(),
        VoucherGroup.code,
    )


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
        .order_by(*_order(settings.exam, today))
    )
    lessons = _last_lessons(db)
    states = []
    for row in db.execute(query):
        is_known = bool(row.held_hours) or row.id in lessons
        finished = _is_finished(row.held_hours, settings.exam) if is_known else None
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
                held_hours=row.held_hours if is_known else None,
                students=row.students,
                average_attendance=share(float(row.attended), float(without_absences)),
                is_finished=finished,
                days_left=None if finished or row.ends_on is None else (row.ends_on - today).days,
            )
        )
    return states


def _students(
    db: Session, settings: AppSettings, today: date, *conditions: ColumnElement[bool]
) -> list[Student]:
    """Students with their hours and marks, the groups in the order of `group_states`."""
    query = (
        select(
            VoucherCitizen.id,
            VoucherCitizen.full_name,
            VoucherCitizen.phones,
            VoucherCitizen.group_id,
            VoucherGroup.code,
            VoucherGroup.course_id,
            VoucherGroup.held_hours,
            _ATTENDED.label("attended"),
        )
        .join(VoucherGroup, VoucherGroup.id == VoucherCitizen.group_id)
        .where(OUR_STUDENT, *conditions)
        .order_by(*_order(settings.exam, today), VoucherCitizen.id)
    )
    lessons = _last_lessons(db)
    return [_student(row, lessons.get(row.group_id), settings.exam) for row in db.execute(query)]


def _student(row: Row[Any], last_lesson: date | None, exam: ExamSettings) -> Student:
    return Student(
        citizen_id=row.id,
        full_name=row.full_name,
        phones=tuple(row.phones),
        group_id=row.group_id,
        group_code=row.code,
        course_id=row.course_id,
        last_lesson_on=last_lesson,
        held_hours=row.held_hours if row.held_hours or last_lesson else None,
        attended=row.attended if last_lesson else None,
        mark=exam_mark(row.attended, row.held_hours, exam) if last_lesson else None,
    )


def _by_name(students: list[Student]) -> list[Student]:
    """The same groups in the same order, inside each one the students in the order of the alphabet."""
    return [
        student
        for _group, members in groupby(students, key=lambda student: student.group_id)
        for student in sorted(members, key=lambda student: name_order(student.full_name))
    ]
