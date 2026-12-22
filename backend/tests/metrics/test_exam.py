"""Groups, their students and the exam, worked out by hand. The course has 120 hours, the exam needs 60.

group   course  held  student           attended  reasoning                                      mark
MAS-02  Massaj  90    Aliyev Vali       30        30 + 30 left = 60 is possible; 30/90 * 120 = 40  pace
                      Zokirov Bobur     44.5      44.5/90 * 120 = 59.3                           pace
                      O'rinova Guli     29.5      29.5 + 30 left = 59.5                          impossible
                      Shodiyev Anvar    45        45/90 * 120 = 60                               good
                      Choriyev Jasur    –         0 + 30 left = 30                               impossible
MAS-01  Massaj  120   Karimov Davron    59.5      finished, half an hour is missing              not admitted
                      Karimova Dilnoza  60        finished, just enough                          good
                      G'aniyev Ilhom    –         finished, never came                           not admitted
SMM-01  SMM     0     Usmonova Lola     –         has not begun                                  –
X-1     –       20    Botirov Said      8         8/20 * 120 = 48                                pace
"""

from __future__ import annotations

import random
from collections.abc import Iterable
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, NamedTuple

import pytest
from sqlalchemy.orm import Session

from app.models import VoucherCitizen, VoucherGroup
from app.services.app_settings import AppSettings, ExamSettings
from app.services.metrics.exam import (
    ExamLists,
    ExamMark,
    GroupState,
    Student,
    exam_lists,
    exam_mark,
    group_state,
    group_states,
    group_students,
    name_order,
)
from app.services.metrics.filters import UNKNOWN
from tests.factories import make_attendance, make_citizen, make_course, make_group

SETTINGS = AppSettings()
TODAY = date(2026, 12, 22)


class World(NamedTuple):
    massaj: int
    smm: int
    mas_1: VoucherGroup
    mas_2: VoucherGroup
    smm_1: VoucherGroup
    x_1: VoucherGroup


def enrol(db: Session, group: VoucherGroup, name: str, hours: str = "0", **values: object) -> VoucherCitizen:
    """A student of the group who came to lessons of four hours, day after day, until the hours were full."""
    student = make_citizen(db, name, group_id=group.id, **values)
    left, day = Decimal(hours), date(2026, 11, 2)
    while left:
        lesson = min(left, Decimal(4))
        make_attendance(db, student, day, str(lesson))
        left, day = left - lesson, day + timedelta(days=1)
    return student


@pytest.fixture
def world(db: Session) -> World:
    massaj, smm = make_course(db, "Massaj").id, make_course(db, "SMM").id
    mas_1 = make_group(
        db, "MAS-01", course_id=massaj, starts_on=date(2026, 9, 1), ends_on=date(2026, 10, 12), held_hours=120
    )
    mas_2 = make_group(
        db, "MAS-02", course_id=massaj, starts_on=date(2026, 11, 2), ends_on=date(2027, 1, 15), held_hours=90
    )
    smm_1 = make_group(db, "SMM-01", course_id=smm, starts_on=date(2026, 12, 23), planned_hours=144)
    x_1 = make_group(db, "X-1", ends_on=date(2026, 12, 20), held_hours=20)

    enrol(db, mas_2, "Choriyev Jasur")
    enrol(db, mas_2, "Zokirov Bobur", "44.5")
    enrol(db, mas_2, "O'rinova Guli", "29.5")
    enrol(db, mas_2, "Aliyev Vali", "30")
    anvar = enrol(db, mas_2, "Shodiyev Anvar", "45")
    make_attendance(db, anvar, date(2026, 9, 1), "8", mas_1)  # before he changed the group
    enrol(db, mas_1, "G'aniyev Ilhom")
    enrol(db, mas_1, "Karimova Dilnoza", "60")
    enrol(db, mas_1, "Karimov Davron", "59.5")
    enrol(db, smm_1, "Usmonova Lola")
    enrol(db, x_1, "Botirov Said", "8")

    enrol(db, mas_1, "Begonayev Bek", "4", is_ours=False)
    enrol(db, mas_1, "Eskiyev Eldor", "4", is_active=False)  # gone from the latest voucher list
    make_citizen(db, "Guruhsiz Gulnora")
    return World(massaj, smm, mas_1, mas_2, smm_1, x_1)


def _marks(students: Iterable[Student]) -> list[tuple[str, str, str | None]]:
    return [(student.group_code, student.full_name, student.mark) for student in students]


def _lists(db: Session, *course_ids: int, settings: AppSettings = SETTINGS) -> ExamLists:
    lists = exam_lists(db, settings, course_ids)
    assert lists is not None
    return lists


# --------------------------------------------------------------------------------------------- the rule
@pytest.mark.parametrize(
    ("attended", "held", "mark"),
    [
        ("0", "0", "good"),  # nothing has happened yet
        ("4", "4", "good"),
        ("2", "4", "good"),  # 2/4 * 120 = 60
        ("1.9", "4", "pace"),  # 57
        ("0", "60", "pace"),  # 0 + 60 left = 60 is still possible
        ("0", "60.1", "impossible"),  # 59.9
        ("16.5", "33", "good"),  # exactly 60, although 16.5/33 has to be multiplied
        ("59.9", "119.9", "pace"),  # 59.9 + 0.1 left = 60; 59.9/119.9 * 120 = 59.95
        ("59.8", "119.9", "impossible"),
        ("60", "119.9", "good"),
        ("59.99", "120", "not_admitted"),
        ("60", "120", "good"),
        ("59", "124", "not_admitted"),  # more lessons than planned
        ("120", "120", "good"),
    ],
)
def test_mark(attended: str, held: str, mark: str) -> None:
    assert exam_mark(Decimal(attended), Decimal(held), SETTINGS.exam) == mark


def test_limits_come_from_the_settings() -> None:
    exam = ExamSettings(group_hours=119.9, min_attendance_hours=59.9)
    assert exam_mark(Decimal("59.90"), Decimal("119.90"), exam) == ExamMark.GOOD
    assert exam_mark(Decimal("59.89"), Decimal("119.90"), exam) == ExamMark.NOT_ADMITTED
    assert exam_mark(Decimal("59.89"), Decimal("119.89"), exam) == ExamMark.PACE


# ---------------------------------------------------------------------------------------------- groups
def test_states_of_all_groups(db: Session, world: World) -> None:
    assert group_states(db, SETTINGS, today=TODAY)[0] == [
        GroupState(
            group_id=world.smm_1.id,
            code="SMM-01",
            course_id=world.smm,
            starts_on=date(2026, 12, 23),
            ends_on=None,
            last_lesson_on=None,
            planned_hours=Decimal(144),
            held_hours=Decimal(0),
            students=1,
            average_attendance=None,  # no lesson yet, nothing to divide by
            is_finished=False,
            days_left=None,
        ),
        GroupState(
            group_id=world.mas_2.id,
            code="MAS-02",
            course_id=world.massaj,
            starts_on=date(2026, 11, 2),
            ends_on=date(2027, 1, 15),
            last_lesson_on=date(2026, 11, 13),  # the twelfth lesson of Shodiyev and Zokirov
            planned_hours=Decimal(120),
            held_hours=Decimal(90),
            students=5,
            average_attendance=149 / 450,  # (30 + 44.5 + 29.5 + 45 + 0) / 5 students / 90 hours
            is_finished=False,
            days_left=24,  # 9 in December and 15 in January
        ),
        GroupState(
            group_id=world.mas_1.id,
            code="MAS-01",
            course_id=world.massaj,
            starts_on=date(2026, 9, 1),
            ends_on=date(2026, 10, 12),
            last_lesson_on=date(2026, 11, 16),
            planned_hours=Decimal(120),
            held_hours=Decimal(120),
            students=3,
            average_attendance=119.5 / 360,  # (59.5 + 60 + 0) / 3 / 120
            is_finished=True,
            days_left=None,
        ),
        GroupState(
            group_id=world.x_1.id,
            code="X-1",
            course_id=None,
            starts_on=None,
            ends_on=date(2026, 12, 20),
            last_lesson_on=date(2026, 11, 3),
            planned_hours=Decimal(120),
            held_hours=Decimal(20),
            students=1,
            average_attendance=0.4,  # 8 / 20
            is_finished=False,
            days_left=-2,  # should have ended two days ago
        ),
    ]


def test_groups_of_chosen_courses(db: Session, world: World) -> None:
    def codes(*course_ids: int) -> list[str]:
        return [group.code for group in group_states(db, SETTINGS, course_ids, today=TODAY)[0]]

    assert codes(world.massaj) == ["MAS-02", "MAS-01"]
    assert codes(world.smm, UNKNOWN) == ["SMM-01", "X-1"]
    assert codes(999) == []


def test_a_page_of_the_groups(db: Session, world: World) -> None:
    def page(settings: AppSettings = SETTINGS, **options: Any) -> tuple[list[str], int]:
        groups, total = group_states(db, settings, today=TODAY, **options)
        return [group.code for group in groups], total

    assert page(limit=2) == (["SMM-01", "MAS-02"], 4)
    assert page(limit=2, offset=2) == (["MAS-01", "X-1"], 4)
    assert page(limit=2, offset=4) == ([], 4)
    assert page(is_finished=True) == (["MAS-01"], 1)
    assert page(is_finished=False, limit=1, offset=1) == (["MAS-02"], 3)
    # The database draws the line exactly where `exam_mark` does.
    world.mas_1.held_hours = Decimal("119.90")
    db.flush()
    for hours, is_finished in ((119.89, True), (119.9, True), (119.901, False), (119.91, False)):
        settings = AppSettings(exam=ExamSettings(group_hours=hours, min_attendance_hours=1))
        assert page(settings, is_finished=True) == ((["MAS-01"], 1) if is_finished else ([], 0))
        state = group_state(db, settings, world.mas_1.id)
        assert state is not None
        assert state.is_finished == is_finished


def test_one_group(db: Session, world: World) -> None:
    state = group_state(db, SETTINGS, world.mas_2.id, today=TODAY)
    assert state == group_states(db, SETTINGS, today=TODAY)[0][1]
    assert group_state(db, SETTINGS, 999) is None


def test_group_without_students_has_no_average(db: Session) -> None:
    group = make_group(db, "MAS-09", held_hours=40)
    enrol(db, group, "Begonayev Bek", "4", is_ours=False)
    state = group_state(db, SETTINGS, group.id)
    assert state is not None
    assert (state.students, state.average_attendance) == (0, None)


def test_nobody_is_judged_without_the_attendance_of_the_group(db: Session, world: World) -> None:
    """The list of groups says "120 hours held", but the lessons of this old group were never imported."""
    old = make_group(db, "ESKI-1", held_hours=120)
    enrol(db, old, "Karimova Dilnoza")
    enrol(db, old, "Aliyev Vali")
    state = group_state(db, SETTINGS, old.id)
    assert state is not None
    assert (state.students, state.is_finished, state.average_attendance) == (2, True, None)
    assert _marks(group_students(db, SETTINGS, [old.id])) == [
        ("ESKI-1", "Aliyev Vali", None),
        ("ESKI-1", "Karimova Dilnoza", None),
    ]
    assert "ESKI-1" not in {student.group_code for student in _lists(db).not_admitted}
    # As soon as one absence is known, the lessons are: now both are really short of hours.
    enrol(db, old, "Zokirov Bobur", "4")
    assert [student.mark for student in group_students(db, SETTINGS, [old.id])] == ["not_admitted"] * 3


# -------------------------------------------------------------------------------------------- students
def test_students_of_a_group_by_name(db: Session, world: World) -> None:
    students = group_students(db, SETTINGS, [world.mas_2.id])
    assert [(student.full_name, student.attended_hours, student.mark) for student in students] == [
        ("Aliyev Vali", Decimal(30), "pace"),
        ("Zokirov Bobur", Decimal("44.5"), "pace"),
        ("O'rinova Guli", Decimal("29.5"), "impossible"),
        ("Shodiyev Anvar", Decimal(45), "good"),  # the 8 hours of his first group stay there
        ("Choriyev Jasur", Decimal(0), "impossible"),
    ]
    first = students[0]
    assert first == Student(
        citizen_id=first.citizen_id,
        full_name="Aliyev Vali",
        group_id=world.mas_2.id,
        group_code="MAS-02",
        course_id=world.massaj,
        last_lesson_on=date(2026, 11, 13),
        attended_hours=Decimal(30),
        held_hours=Decimal(90),
        mark=ExamMark.PACE,
    )
    assert _marks(group_students(db, SETTINGS, [world.smm_1.id])) == [("SMM-01", "Usmonova Lola", None)]
    assert group_students(db, SETTINGS, [999]) == []


def test_tenths_of_an_hour_add_up_exactly(db: Session) -> None:
    """Ten times 0.1 is 0.9999999999999999 for a database that counts in binary fractions."""
    group = make_group(db, held_hours=2)
    student = make_citizen(db, group_id=group.id)
    for day in range(1, 11):
        make_attendance(db, student, date(2026, 12, day), "0.1")
    settings = AppSettings(exam=ExamSettings(group_hours=2, min_attendance_hours=1))
    assert [student.mark for student in group_students(db, settings, [group.id])] == [ExamMark.GOOD]


# ----------------------------------------------------------------------------------------------- lists
def test_who_is_not_admitted_and_who_is_at_risk(db: Session, world: World) -> None:
    lists = _lists(db)
    assert _marks(lists.not_admitted) == [
        ("MAS-01", "Karimov Davron", "not_admitted"),
        ("MAS-01", "G'aniyev Ilhom", "not_admitted"),
    ]
    assert _marks(lists.at_risk) == [
        ("MAS-02", "Aliyev Vali", "pace"),
        ("MAS-02", "Zokirov Bobur", "pace"),
        ("MAS-02", "O'rinova Guli", "impossible"),
        ("MAS-02", "Choriyev Jasur", "impossible"),
        ("X-1", "Botirov Said", "pace"),
    ]


def test_lists_of_chosen_courses(db: Session, world: World) -> None:
    assert _lists(db, world.smm) == ExamLists((), ())
    assert _marks(_lists(db, world.smm, UNKNOWN).at_risk) == [("X-1", "Botirov Said", "pace")]
    massaj = _lists(db, world.massaj)
    assert (len(massaj.not_admitted), len(massaj.at_risk)) == (2, 4)


def test_recent_lists_leave_out_groups_without_lessons(db: Session, world: World) -> None:
    """Counted back from the newest lesson of all groups, which is the one of MAS-01 on 16 November."""

    def groups(recent_days: int) -> tuple[set[str], set[str]]:
        settings = AppSettings(exam=ExamSettings(recent_days=recent_days))
        lists = exam_lists(db, settings, recent_only=True)
        assert lists is not None
        not_admitted, at_risk = lists.not_admitted, lists.at_risk
        return {student.group_code for student in not_admitted}, {student.group_code for student in at_risk}

    assert groups(13) == ({"MAS-01"}, {"MAS-02", "X-1"})  # since 3 November
    assert groups(12) == ({"MAS-01"}, {"MAS-02"})
    assert groups(3) == ({"MAS-01"}, {"MAS-02"})  # since 13 November
    assert groups(2) == ({"MAS-01"}, set())


def test_other_limits_give_other_lists(db: Session, world: World) -> None:
    """With a course of 90 hours that needs 30 of them, the group with 90 held hours is finished, too."""
    settings = AppSettings(exam=ExamSettings(group_hours=90, min_attendance_hours=30))
    lists = _lists(db, world.massaj, settings=settings)
    assert _marks(lists.not_admitted) == [
        ("MAS-02", "O'rinova Guli", "not_admitted"),  # 29.5
        ("MAS-02", "Choriyev Jasur", "not_admitted"),
        ("MAS-01", "G'aniyev Ilhom", "not_admitted"),
    ]
    assert lists.at_risk == ()


def test_without_any_attendance_there_are_no_lists(db: Session) -> None:
    """Two empty lists would say that everybody is fine."""
    assert group_states(db, SETTINGS) == ([], 0)
    assert exam_lists(db, SETTINGS) is None
    enrol(db, make_group(db, held_hours=120), "Karimova Dilnoza")
    assert exam_lists(db, SETTINGS) is None


# ----------------------------------------------------------------------------------------------- names
def test_names_follow_the_uzbek_alphabet() -> None:
    in_order = [
        "Abdullayev Vali",
        "Cruz Ana",
        "Dadayev Bek",
        "Is'hoqov Bek",  # s and h are two letters here, and h stands before l
        "Islomov Bek",
        "Izzatov Bek",
        "Ishonov Bek",  # sh stands after z
        "Karimov",
        "Karimov Aziz",
        "Karimov O'ktam",
        "Karimov Shuhrat Ali o'g'li",
        "Karimov Shuhrat Vali o'g'li",
        "Karimova Aziza",  # the surname decides first
        "Mansurov Bek",
        "Mangliyev Bek",
        "Olimov Bek",
        "Qo'ng'irov Bek",  # n and g', not ng
        "Qo'nchiyev Bek",
        "Vohidov Bek",
        "Weber Otto",
        "Xolov Bek",
        "Zokirov Bek",
        "O'rinov Bek",
        "G'aniyev Bek",
        "Shodiyev Bek",
        "Choriyev Bek",
    ]
    mixed = random.Random(7).sample(in_order, len(in_order))
    assert sorted(mixed, key=name_order) == in_order
