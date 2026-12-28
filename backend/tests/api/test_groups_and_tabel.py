"""Groups, students at risk and the monthly attendance sheet.

group   held  students and their hours                                     last lesson
SMM-02  40    Aliyev 30, Boboyev 0                                         18 December
MAS-01  120   Karimova 60, Olimova 59.5, Zokirova 20; a stranger 0         11 December
MAS-00  120   Eskiyev 10                                                   1 June
SMM-03  0     Yangiyev, no attendance yet                                  –

The voucher list has two phone numbers of Olimova and none of the others.
"""

from __future__ import annotations

from datetime import date
from typing import Any, NamedTuple

import pytest
from sqlalchemy.orm import Session

from app.core import permissions
from app.core.permissions import Permission
from app.models import VoucherGroup
from app.models.enums import Role
from app.services.app_settings import save_section
from tests.api.conftest import Panel
from tests.factories import make_attendance, make_citizen, make_course, make_district, make_group, phone

LIMITS = {"group_hours": 120.0, "min_attendance_hours": 60.0, "recent_days": 30}
FINE = {"not_admitted": 0, "impossible": 0, "pace": 0}


class Groups(NamedTuple):
    massaj: int
    smm: int
    active: int
    finished: int
    old: int
    new: int


@pytest.fixture
def groups(db: Session) -> Groups:
    massaj, smm = make_course(db, "Massaj").id, make_course(db, "SMM").id

    def group(code: str, last_lesson: date | None, students: dict[str, str | None], **values: Any) -> int:
        made: VoucherGroup = make_group(db, code, **values)
        for name, hours in students.items():
            phones = [phone(1), phone(2)] if name == "Olimova Oydin" else []
            student = make_citizen(db, name, group_id=made.id, phones=phones, is_ours=name != "Begonayev Bek")
            if last_lesson and hours:
                make_attendance(db, student, last_lesson, hours)
        return made.id

    december, june = date(2026, 12, 1), date(2026, 6, 1)
    ids = Groups(
        massaj,
        smm,
        active=group(
            "SMM-02",
            date(2026, 12, 18),
            {"Boboyev Bek": "0", "Aliyev Vali": "30"},
            course_id=smm,
            starts_on=december,
            ends_on=date(2027, 1, 10),
            held_hours=40,
        ),
        finished=group(
            "MAS-01",
            date(2026, 12, 11),
            {"Zokirova Zuhra": "20", "Olimova Oydin": "59.5", "Karimova Dilnoza": "60", "Begonayev Bek": "0"},
            course_id=massaj,
            starts_on=date(2026, 11, 2),
            ends_on=date(2026, 12, 11),
            held_hours=120,
        ),
        old=group("MAS-00", june, {"Eskiyev Eldor": "10"}, starts_on=date(2026, 4, 1), held_hours=120),
        new=group("SMM-03", None, {"Yangiyev Yusuf": None}, course_id=smm, starts_on=date(2026, 12, 21)),
    )
    db.commit()
    return ids


def test_groups_that_still_run_come_first(rahbar: Panel, groups: Groups) -> None:
    page = rahbar.get("/groups")
    assert (page["total"], page["limits"]) == (4, LIMITS)
    assert page["counts"] == {"active": 1, "finished": 2, "unknown": 1}
    assert [group["code"] for group in page["items"]] == ["SMM-02", "SMM-03", "MAS-01", "MAS-00"]
    active, new, finished, old = page["items"]
    assert active == {
        "id": groups.active,
        "code": "SMM-02",
        "course": {"id": groups.smm, "name": "SMM"},
        "starts_on": "2026-12-01",
        "ends_on": "2027-01-10",
        "planned_hours": 120.0,
        "held_hours": 40.0,
        "students": 2,
        "average_attendance": 0.375,  # 30 / (2 * 40)
        "is_finished": False,
        "days_left": 19,
        "last_lesson_on": "2026-12-18",
        # Boboyev: 0 of 40 hours, but 80 are left; Aliyev: 30 / 40 * 120 = 90
        "problems": {**FINE, "pace": 1},
    }
    assert (finished["is_finished"], finished["days_left"], finished["students"]) == (True, None, 3)
    assert finished["average_attendance"] == pytest.approx(139.5 / 360)
    assert finished["problems"] == {**FINE, "not_admitted": 2}
    # the exam of the old group is over, but in its own row the result stays
    assert (old["course"], old["problems"]) == (None, {**FINE, "not_admitted": 1})
    assert (new["average_attendance"], new["last_lesson_on"], new["problems"]) == (None, None, None)
    assert (new["held_hours"], new["is_finished"]) == (None, None)  # not "0 of 120 hours, running"


def test_filters_and_pages_of_the_groups(rahbar: Panel, groups: Groups) -> None:
    def codes(**params: Any) -> list[str]:
        return [group["code"] for group in rahbar.get("/groups", **params)["items"]]

    assert codes(progress="finished") == ["MAS-01", "MAS-00"]
    assert codes(progress="active") == ["SMM-02"]
    assert codes(progress="unknown") == ["SMM-03"]
    assert codes(course_id=groups.massaj) == ["MAS-01"]
    assert codes(course_id=[0, groups.massaj], progress="finished") == ["MAS-01", "MAS-00"]
    assert (len(codes(page_size=3)), codes(page_size=3, page=2)) == (3, ["MAS-00"])
    assert rahbar.get("/groups", page_size=3, page=2)["total"] == 4
    # The numbers on the buttons follow the course, not the chosen list.
    counts = rahbar.get("/groups", course_id=groups.smm, progress="finished")["counts"]
    assert counts == {"active": 1, "finished": 0, "unknown": 1}
    assert rahbar.status("/groups", progress="stopped") == 422


def test_students_of_a_group(rahbar: Panel, groups: Groups) -> None:
    detail = rahbar.get(f"/groups/{groups.finished}")
    assert (detail["group"]["code"], detail["limits"]) == ("MAS-01", LIMITS)
    assert detail["group"]["problems"] == {**FINE, "not_admitted": 2}
    assert [(s["full_name"], s["attended_hours"], s["mark"]) for s in detail["students"]] == [
        ("Karimova Dilnoza", 60.0, "good"),
        ("Olimova Oydin", 59.5, "not_admitted"),
        ("Zokirova Zuhra", 20.0, "not_admitted"),
    ]
    assert detail["students"][1] == {
        "id": detail["students"][1]["id"],
        "full_name": "Olimova Oydin",
        "phones": [phone(1), phone(2)],
        "group": {"id": groups.finished, "code": "MAS-01"},
        "course": {"id": groups.massaj, "name": "Massaj"},
        "held_hours": 120.0,
        "last_lesson_on": "2026-12-11",
        "attended_hours": 59.5,
        "attendance": pytest.approx(59.5 / 120),
        "left_hours": 0.0,
        "missing_hours": 0.5,
        "reachable_hours": 59.5,
        "projected_hours": 59.5,
        "mark": "not_admitted",
    }
    (newcomer,) = rahbar.get(f"/groups/{groups.new}")["students"]
    known = {name for name, value in newcomer.items() if value is not None}
    assert known == {"id", "full_name", "phones", "group", "course"}  # everything about hours is unknown
    assert newcomer["phones"] == []


def test_what_a_student_can_still_reach(rahbar: Panel, groups: Groups) -> None:
    """The group has held 40 of 120 hours, the exam needs 60 of them."""
    names = ("full_name", "attended_hours", "attendance", "left_hours", "missing_hours")
    ends = ("reachable_hours", "projected_hours", "mark")
    students = rahbar.get(f"/groups/{groups.active}")["students"]
    assert [tuple(student[name] for name in names + ends) for student in students] == [
        ("Aliyev Vali", 30.0, 0.75, 80.0, 30.0, 110.0, 90.0, "good"),  # 30 + 80; 30 / 40 * 120
        ("Boboyev Bek", 0.0, 0.0, 80.0, 60.0, 80.0, 0.0, "pace"),
    ]


def test_unknown_group(rahbar: Panel, groups: Groups) -> None:
    assert rahbar.refused("/groups/999999") == (404, "not_found", {})
    assert rahbar.status("/groups/abc") == 422


def test_students_with_a_problem(rahbar: Panel, groups: Groups) -> None:
    page = rahbar.get("/groups/exam")
    # the exam of MAS-00 was half a year ago
    assert [(s["full_name"], s["mark"]) for s in page["items"]] == [
        ("Olimova Oydin", "not_admitted"),
        ("Zokirova Zuhra", "not_admitted"),
        ("Boboyev Bek", "pace"),
    ]
    assert (page["total"], page["limits"]) == (3, LIMITS)
    assert page["counts"] == {"not_admitted": 2, "impossible": 0, "pace": 1}

    everybody = rahbar.get("/groups/exam", all_groups=True)
    assert (everybody["total"], everybody["counts"]["not_admitted"]) == (4, 3)
    assert everybody["items"][2]["full_name"] == "Eskiyev Eldor"


def test_whoever_calls_the_students_needs_the_permission_to_see_their_numbers(
    rahbar: Panel, groups: Groups, monkeypatch: pytest.MonkeyPatch
) -> None:
    def phones() -> list[dict[str, list[str]]]:
        answers = (rahbar.get("/groups/exam")["items"], rahbar.get(f"/groups/{groups.finished}")["students"])
        return [{s["full_name"]: s["phones"] for s in students if s["phones"]} for students in answers]

    assert phones() == [{"Olimova Oydin": [phone(1), phone(2)]}] * 2
    allowed = permissions.ROLE_PERMISSIONS[Role.RAHBAR] - {Permission.PHONES_VIEW}
    monkeypatch.setitem(permissions.ROLE_PERMISSIONS, Role.RAHBAR, allowed)
    assert phones() == [{"Olimova Oydin": ["+998 00 *** ** 01", "+998 00 *** ** 02"]}] * 2


def test_filters_of_the_problems(rahbar: Panel, groups: Groups) -> None:
    def names(**params: Any) -> list[str]:
        return [student["full_name"] for student in rahbar.get("/groups/exam", **params)["items"]]

    assert names(mark="pace") == ["Boboyev Bek"]
    assert names(mark=["pace", "impossible"], course_id=groups.massaj) == []
    assert names(course_id=groups.massaj) == ["Olimova Oydin", "Zokirova Zuhra"]
    assert names(course_id=0, all_groups=True) == ["Eskiyev Eldor"]
    assert (len(names(page_size=2)), names(page_size=2, page=2)) == (2, ["Boboyev Bek"])
    chosen = rahbar.get("/groups/exam", mark="pace")
    assert (chosen["total"], chosen["counts"]["not_admitted"]) == (1, 2)  # the numbers on the buttons stay
    assert rahbar.status("/groups/exam", mark="good") == 422


def test_limits_come_from_the_settings(db: Session, rahbar: Panel, groups: Groups) -> None:
    save_section(db, "exam", {"min_attendance_hours": 20, "recent_days": 365})
    db.commit()
    page = rahbar.get("/groups/exam")
    assert page["limits"] == {"group_hours": 120.0, "min_attendance_hours": 20.0, "recent_days": 365}
    assert [student["full_name"] for student in page["items"]] == ["Eskiyev Eldor", "Boboyev Bek"]


def test_without_attendance_nobody_can_tell(db: Session, rahbar: Panel) -> None:
    make_citizen(db, group_id=make_group(db, "A", held_hours=120).id)
    db.commit()
    page = rahbar.get("/groups/exam")
    assert (page["items"], page["total"], page["counts"]) == ([], 0, None)
    (group,) = rahbar.get("/groups")["items"]
    assert (group["students"], group["average_attendance"], group["problems"]) == (1, None, None)


# ------------------------------------------------------------------------------------------------- tabel
@pytest.fixture
def districts(db: Session) -> tuple[int, int]:
    """Two students from Yunusobod in different groups, one from Chilonzor."""
    yunusobod, chilonzor = make_district(db, "Yunusobod").id, make_district(db, "Chilonzor").id
    first, second = make_group(db, "MAS-01"), make_group(db, "SMM-01")
    shodiyev = make_citizen(db, "Shodiyev Anvar", group_id=second.id, district_id=yunusobod)
    aliyev = make_citizen(db, "Aliyev Vali", group_id=first.id, district_id=yunusobod)
    olimov = make_citizen(db, "Olimov Jasur", group_id=first.id, district_id=chilonzor)
    for student, day, hours in (
        (shodiyev, 28, "4"),
        (aliyev, 1, "4"),
        (aliyev, 3, "0"),
        (aliyev, 5, "2.5"),
        (olimov, 1, "4"),
    ):
        make_attendance(db, student, date(2026, 2, day), hours)
    make_attendance(db, shodiyev, date(2026, 3, 1))
    db.commit()
    return yunusobod, chilonzor


def test_sheet_of_a_month(rahbar: Panel, districts: tuple[int, int]) -> None:
    yunusobod, _ = districts
    tabel = rahbar.get("/tabel", year=2026, month=2, district_id=yunusobod)
    assert (tabel["year"], tabel["month"], len(tabel["days"])) == (2026, 2, 28)
    assert tabel["days"][0] == {"day": "2026-02-01", "is_weekend": True}  # a Sunday
    assert tabel["days"][1] == {"day": "2026-02-02", "is_weekend": False}
    assert tabel["districts"] == [{"id": yunusobod, "name": "Yunusobod", "region": "Toshkent shahri"}]
    aliyev, shodiyev = tabel["rows"]
    assert (aliyev["full_name"], aliyev["total"], len(aliyev["hours"])) == ("Aliyev Vali", 6.5, 28)
    assert aliyev["hours"][:6] == [4.0, None, 0.0, None, 2.5, None]
    assert (shodiyev["full_name"], shodiyev["total"], shodiyev["hours"][27]) == ("Shodiyev Anvar", 4.0, 4.0)
    assert tabel["signers"] == {
        "director_title": "Direktor",
        "director_name": "M. K. Karimbekova",
        "responsible_title": "Mas'ul xodim",
        "responsible_name": "",
    }


def test_choice_of_districts(rahbar: Panel, districts: tuple[int, int]) -> None:
    def names(**params: Any) -> list[str]:
        tabel = rahbar.get("/tabel", year=2026, month=2, **params)
        return [row["full_name"] for row in tabel["rows"]]

    yunusobod, chilonzor = districts
    assert names() == ["Aliyev Vali", "Olimov Jasur", "Shodiyev Anvar"]
    assert names(district_id=chilonzor) == ["Olimov Jasur"]
    assert names(district_id=[yunusobod, chilonzor]) == names()
    assert names(district_id=0) == []
    assert rahbar.get("/tabel", year=2026, month=2)["districts"] == []
    assert rahbar.get("/tabel", year=2026, month=4)["rows"] == []


@pytest.mark.parametrize(
    "params",
    [{}, {"year": 2026}, {"year": 2026, "month": 13}, {"year": 2026, "month": 0}, {"year": 1999, "month": 1}],
)
def test_wrong_month(rahbar: Panel, params: dict[str, int]) -> None:
    assert rahbar.status("/tabel", **params) == 422
