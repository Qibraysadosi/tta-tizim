"""Study groups, their students and who may take the exam (TZ 2.4, 4.8 page 7)."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import Page
from app.schemas.indicators import FilterIds, Named, Result
from app.services.metrics.exam import ExamMark, GroupProgress


class GroupSearch(BaseModel):
    course_id: FilterIds = Field(default=[], description="0: the direction of the group is not recognised")
    progress: GroupProgress | None = Field(
        default=None,
        description="`finished`: has held all hours of the course. `unknown`: the group has not begun, or "
        "its attendance was never uploaded",
    )


class ProblemSearch(BaseModel):
    course_id: FilterIds = Field(default=[], description="0: the direction of the group is not recognised")
    mark: list[Literal[ExamMark.NOT_ADMITTED, ExamMark.IMPOSSIBLE, ExamMark.PACE]] = Field(
        default=[], max_length=10, description="Several: any of them"
    )
    all_groups: bool = Field(
        default=False, description="false: only groups that had a lesson lately (`limits.recent_days`)"
    )


class ExamLimits(Result):
    """The numbers behind the marks, from the settings."""

    group_hours: float = Field(description="Hours after which a group is finished")
    min_attendance_hours: float = Field(description="Hours that a student needs for the exam")
    recent_days: int = Field(description="Without a lesson for longer than this the exam of a group is over")


class ProblemCounts(BaseModel):
    """Students with a problem, by mark."""

    not_admitted: int = Field(description="The group is finished, the hours are not enough")
    impossible: int = Field(description="Not enough even without another absence")
    pace: int = Field(description="Not enough if the student goes on like this")


class GroupRow(BaseModel):
    id: int
    code: str
    course: Named | None = Field(description="null: the direction of the group is not recognised")
    starts_on: date | None
    ends_on: date | None
    planned_hours: float
    held_hours: float | None = Field(description="null: there is no attendance of the group")
    students: int
    average_attendance: float | None = Field(
        description="Mean part of the held hours that a student attended; null: no lessons yet, or not known"
    )
    is_finished: bool | None = Field(description="null together with `held_hours`")
    days_left: int | None = Field(description="Until `ends_on`, negative when it has passed")
    last_lesson_on: date | None = Field(description="null: no attendance yet")
    problems: ProblemCounts | None = Field(description="null together with `average_attendance`")


class GroupCounts(BaseModel):
    """Groups of the chosen courses, whatever `progress` says."""

    active: int
    finished: int
    unknown: int = Field(description="Without attendance: nobody can tell whether they are running")


class GroupPage(Page[GroupRow]):
    """First the groups that run now, the one that ends soonest on top; then those whose last day was more
    than two weeks ago although hours are missing, those without attendance, and the finished ones, newest
    first.
    """

    counts: GroupCounts
    limits: ExamLimits


class GroupRef(BaseModel):
    id: int
    code: str


class StudentRow(BaseModel):
    id: int
    full_name: str
    phones: list[str] = Field(
        description="As in the voucher list; masked without the permission `phones:view`"
    )
    group: GroupRef
    course: Named | None = Field(description="Of the group")
    held_hours: float | None = Field(description="Of the group; null: there is no attendance of it")
    last_lesson_on: date | None = Field(description="Of the group")
    attended_hours: float | None = Field(
        description="null, here and below: no attendance of the group was imported yet"
    )
    attendance: float | None = Field(description="Part of the held hours that the student attended")
    left_hours: float | None = Field(description="Lessons that the group still has before it")
    missing_hours: float | None = Field(description="Until the minimum for the exam; 0: it is reached")
    reachable_hours: float | None = Field(description="Hours in the end if no lesson is missed any more")
    projected_hours: float | None = Field(
        description="Hours in the end if the student goes on coming as rarely as so far"
    )
    mark: ExamMark | None


class GroupDetail(BaseModel):
    group: GroupRow
    students: list[StudentRow] = Field(description="By name")
    limits: ExamLimits


class StudentPage(Page[StudentRow]):
    """Students with a problem: first all who are not admitted, then those at risk. The groups stand in the
    order of `GroupPage`, inside a group the students go by name.
    """

    counts: ProblemCounts | None = Field(
        description="Whatever `mark` says; null: no attendance was imported yet"
    )
    limits: ExamLimits
