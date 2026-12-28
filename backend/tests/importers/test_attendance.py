"""Attendance and groups: both shapes of the file, whose hours they are, and what a corrected file changes."""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import date, time, timedelta
from decimal import Decimal
from itertools import product
from pathlib import Path
from typing import Any

import pytest
from openpyxl.worksheet.worksheet import Worksheet
from sintetik.catalog import COURSES
from sintetik.files import write_attendance, write_vouchers
from sintetik.people import SURNAMES
from sintetik.world import SyntheticGroup, World, WorldConfig, build_world
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.db.seed import ensure_defaults
from app.models import Attendance, Course, ImportBatch, VoucherCitizen, VoucherGroup
from app.models.enums import CitizenOrigin, ImportKind, ImportStatus, NameLevel, VoucherStatus
from app.schemas.imports import ImportMappingIn
from app.services.importers import attendance, detect
from app.services.importers.attendance import AttendanceImporter, day_columns
from app.services.importers.mapping import check_options, open_tables, suggest
from app.services.importers.tabular import open_sheets, read_table
from tests.factories import make_citizen, make_course, make_group
from tests.importers.conftest import Imports
from tests.importers.helpers import Rows, csv_file, excel_time, save, workbook, xlsx

TODAY = date(2026, 12, 22)
DILNOZA, VALI, SAID = "Karimova Dilnoza Alisher qizi", "Aliyev Vali Anvar o'g'li", "Umarov Said Botir o'g'li"
DAYS = ("01.12.2026", "02.12.2026", "03.12.2026")

Hours = dict[tuple[str, str], dict[str, str]]


@pytest.fixture(autouse=True)
def _today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(attendance, "local_today", lambda: TODAY)


@pytest.fixture(scope="module")
def world() -> World:
    return build_world(WorldConfig(end=TODAY, leads=300, citizens=120, groups=6, days=90))


def load(imports: Imports, content: bytes, **options: bool | int) -> ImportBatch:
    """Import a file through the wizard, agreeing with its suggestions except for `options`."""
    batch = imports.upload(content, kind=ImportKind.ATTENDANCE, remap=True).batch
    answer = AttendanceImporter.options | options
    batch = imports.run(imports.agree(batch, options=answer))
    if batch.status == ImportStatus.NEEDS_MAPPING:  # much would disappear: it asks before that happens
        batch = imports.run(imports.agree(batch, options=answer))
    return batch


def wide(*rows: Sequence[Any], days: Sequence[Any] = DAYS, sheet: str = "Davomat") -> bytes:
    return workbook({sheet: [("Guruh", "F.I.Sh.", *days), *rows]})


def long(*rows: Sequence[Any]) -> bytes:
    return xlsx(("Guruh", "F.I.Sh.", "Sana", "Soat"), *rows)


def stored(db: Session) -> Hours:
    """(group, student) -> day of the month and month -> hours."""
    db.expire_all()
    result: Hours = defaultdict(dict)
    query = (
        select(VoucherGroup.code, VoucherCitizen.full_name, Attendance.day, Attendance.hours)
        .join(Attendance.group)
        .join(Attendance.citizen)
        .order_by(Attendance.day)
    )
    for code, name, day, hours in db.execute(query):
        result[code, name][f"{day:%d.%m}"] = f"{hours.normalize():f}"
    return dict(result)


def students(db: Session) -> dict[str, tuple[str | None, bool]]:
    """Name -> present group and whether the student counts."""
    db.expire_all()
    rows = db.scalars(select(VoucherCitizen).order_by(VoucherCitizen.id))
    return {row.full_name: (row.group.code if row.group else None, row.is_active) for row in rows}


def held(db: Session) -> dict[str, Decimal]:
    db.expire_all()
    return {group.code: group.held_hours for group in db.scalars(select(VoucherGroup))}


def counts(batch: ImportBatch) -> tuple[int, int, int, int]:
    """(new, updated, skipped, wrong) rows of a finished import."""
    assert batch.status == ImportStatus.DONE, (batch.summary, batch.errors)
    return batch.rows_new, batch.rows_updated, batch.rows_skipped, batch.rows_error


def errors(batch: ImportBatch) -> list[tuple[int | None, str, str | None]]:
    return [(error["row"], error["code"], error["params"].get("day")) for error in batch.errors]


# --- The synthetic centre ---------------------------------------------------------------------------------


def long_rows(groups: Iterable[SyntheticGroup]) -> list[tuple[Any, ...]]:
    return [
        (group.code, member.person.official_name, day, member.attendance.get(day, 0))
        for group in groups
        for day in group.held_days(TODAY)
        for member in group.members
    ]


def world_hours(world: World) -> Hours:
    return {
        (group.code, member.person.official_name): {
            f"{day:%d.%m}": str(member.attendance.get(day, 0)) for day in group.held_days(TODAY)
        }
        for group in world.groups
        for member in group.members
    }


@pytest.mark.parametrize("shape", ["wide", "long"])
def test_synthetic_file_gives_the_hours_of_the_world(
    imports: Imports, db: Session, tmp_path: Path, world: World, shape: str
) -> None:
    ensure_defaults(db)
    db.commit()
    path = write_attendance(world, tmp_path / "davomat.xlsx")
    rows = long_rows(world.groups)
    content = path.read_bytes() if shape == "wide" else long(*rows)
    batch = imports.load(content)
    assert batch.kind == ImportKind.ATTENDANCE
    assert stored(db) == world_hours(world)
    members = sum(len(group.members) for group in world.groups)
    assert batch.summary["days_new"] == len(rows)
    assert (batch.summary["students"], batch.summary["new_students"]) == (members, members)
    assert (batch.rows_error, batch.errors) == (0, [])

    again = imports.load(content)
    assert counts(again) == (0, 0, batch.rows_new, 0)
    assert [again.summary[f"days_{what}"] for what in ("new", "updated", "removed")] == [0, 0, 0]


def test_synthetic_groups(imports: Imports, db: Session, tmp_path: Path, world: World) -> None:
    ensure_defaults(db)
    db.commit()
    batch = imports.load(write_attendance(world, tmp_path / "davomat.xlsx").read_bytes())
    courses = {course.id: course.name for course in db.scalars(select(Course))}
    assert [
        (
            group.code,
            courses[group.course_id or 0],
            group.raw_direction,
            group.starts_on,
            group.ends_on,
            group.planned_hours,
            group.held_hours,
            group.import_batch_id,
        )
        for group in db.scalars(select(VoucherGroup).order_by(VoucherGroup.id))
    ] == [
        (
            group.code,
            COURSES[group.course].name,
            COURSES[group.course].direction,
            group.start,
            group.lesson_days[-1],
            Decimal(120),
            Decimal(4 * len(group.held_days(TODAY))),
            batch.id,
        )
        for group in world.groups
    ]
    assert batch.summary["sheets"] == ["Гуруҳлар", "11.2026", "12.2026"]
    assert [batch.summary[key] for key in ("groups", "new_groups", "unknown_courses")] == [6, 6, 0]


@pytest.mark.parametrize("first", ["vouchers", "attendance"])
def test_voucher_list_and_attendance_meet_in_either_order(
    imports: Imports, db: Session, tmp_path: Path, world: World, first: str
) -> None:
    """Every student is one person in the database, whichever file came first."""
    ensure_defaults(db)
    db.commit()
    files = {
        "vouchers": write_vouchers(world, tmp_path / "vaucherlar.xlsx"),
        "attendance": write_attendance(world, tmp_path / "davomat.xlsx"),
    }
    for name in (first, *(files.keys() - {first})):
        assert imports.load(files[name].read_bytes()).rows_error == 0
    citizens = db.scalars(select(VoucherCitizen)).all()
    assert len(citizens) == len(world.citizens)
    assert {citizen.origin for citizen in citizens} == {CitizenOrigin.VOUCHER}
    assert {c.application_no: c.group.code if c.group else None for c in citizens} == {
        c.application_no: c.group.code if c.group else None for c in world.citizens
    }
    assert stored(db) == world_hours(world)


# --- Columns ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("header", "row"),
    [
        (("Guruh", "F.I.Sh.", "Sana", "Soat"), ("M-1", DILNOZA, DAYS[0], 4)),
        (("Гуруҳ рақами", "Ўқувчи", "Дарс санаси", "Қатнашган соати"), ("M-1", DILNOZA, DAYS[0], 4)),
        (("№", "Группа", "ФИО слушателя", "Дата занятия", "Кол-во часов"), (1, "M-1", DILNOZA, DAYS[0], 4)),
        (("Номер группы", "ФИО", "Дата", "Посещаемость"), ("M-1", DILNOZA, DAYS[0], "+")),
        (("Group code", "Full name", "Date", "Hours"), ("M-1", DILNOZA, DAYS[0], 4)),
        (
            ("Guruh kodi", "Familiyasi", "Ismi", "Otasining ismi", "Kun", "Davomat"),
            ("M-1", "Karimova", "Dilnoza", "Alisher qizi", DAYS[0], "keldi"),
        ),
    ],
)
def test_columns_of_the_long_shape(
    imports: Imports, db: Session, header: Sequence[str], row: Sequence[Any]
) -> None:
    assert counts(imports.load(xlsx(header, row))) == (1, 0, 0, 0)
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "4"}}


@pytest.mark.parametrize(
    "header",
    [
        ("Гуруҳ рақами", "Йўналиш", "Бошланган сана", "Тугаш санаси", "Режадаги соат", "Ўтилган соат"),
        ("Guruh", "Kasb nomi", "O'qish boshlanishi", "Tugaydigan kuni", "Reja bo'yicha soat", "O'tgan soat"),
        ("Группа", "Профессия", "Дата начала", "Дата окончания", "Часов по плану", "Проведено часов"),
        ("Group", "Course", "Start date", "End date", "Planned hours", "Held hours"),
    ],
)
def test_columns_of_the_groups(tmp_path: Path, header: Sequence[str]) -> None:
    row = ("MAS-01", "Massaj", "01.12.2026", "15.01.2027", 120, 64)
    with open_tables(save(tmp_path, xlsx(header, row)), AttendanceImporter.fields) as source:
        found = suggest(source.headers().values(), source.samples(), AttendanceImporter.fields)
        place = {key: item.index for key, item in source.headers().items()}
    names = ("group", "direction", "starts_on", "ends_on", "planned_hours", "held_hours")
    assert {name: place[key] for name, key in found.items()} == {name: i for i, name in enumerate(names)}


def test_name_of_the_teacher_is_not_offered(tmp_path: Path) -> None:
    for header in (
        ("Гуруҳ", "Ўқитувчи Ф.И.Ш.", "Ўқувчи Ф.И.Ш.", *DAYS),
        ("Группа", "Ф.И.О. преподавателя", "Ф.И.О.", *DAYS),
        ("Guruh", "Mas'ul xodim F.I.Sh.", "F.I.Sh.", *DAYS),
    ):
        content = xlsx(header, ("M-1", "Rahimov Bek", DILNOZA, 4, 4, 4))
        with open_tables(save(tmp_path, content), AttendanceImporter.fields) as source:
            chosen = suggest(source.headers().values(), source.samples(), AttendanceImporter.fields)
            assert source.headers()[chosen["name"]].title == header[2]


def test_row_that_says_there_is_no_group(imports: Imports, db: Session) -> None:
    marks = ("-", "йўқ", "0", "guruhga biriktirilmagan")
    batch = load(imports, wide(("M-1", DILNOZA, 4, 4, 4), *((mark, VALI, 4, 4, 4) for mark in marks)))
    assert [code for _, code, _ in errors(batch)] == ["no_group"] * 4
    assert held(db).keys() == {"M-1"}


def test_file_with_groups_only(imports: Imports, db: Session) -> None:
    make_course(db, "Massaj")
    db.commit()
    header = ("Guruh", "Yo'nalish", "Boshlangan sana", "Tugash sanasi", "Reja soati", "O'tilgan soat")
    rows = (
        ("MAS-01", "Massaj", DAYS[0], None, "120 soat", 64),
        ("X-1", "Astronomiya", None, None, None, None),
    )
    batch = load(imports, workbook({"Guruhlar": [header, *rows]}))
    assert counts(batch) == (2, 0, 0, 0)
    assert batch.summary["unknown_courses"] == 1
    assert held(db) == {"MAS-01": Decimal(64), "X-1": Decimal(0)}


@pytest.mark.parametrize(
    ("sheets", "kind"),
    [
        ({"Davomat": [("Guruh", "F.I.Sh.", 1, 2, 3), ("M-1", DILNOZA, 4, 4, 0)]}, ImportKind.ATTENDANCE),
        ({"1": [("Guruh", "F.I.Sh.", *DAYS), ("M-1", DILNOZA, 4, 4, 0)]}, ImportKind.ATTENDANCE),
        ({"1": [("Guruh", "F.I.Sh.", "Sana", "Soat"), ("M-1", DILNOZA, DAYS[0], 4)]}, ImportKind.ATTENDANCE),
        ({"Guruhlar": [("Guruh", "Yo'nalish"), ("M-1", "Massaj")]}, ImportKind.ATTENDANCE),
        (
            {"1": [("Guruh", "F.I.Sh.", "Tanlagan kursi", "Izoh"), ("M-1", DILNOZA, "Massaj", "")]},
            ImportKind.SHEET,
        ),
        ({"1": [("Guruh", "F.I.Sh."), ("M-1", DILNOZA)]}, None),
    ],
)
def test_kind_is_recognised(tmp_path: Path, sheets: dict[str, Rows], kind: ImportKind | None) -> None:
    assert detect.detect(save(tmp_path, workbook(sheets))) == kind


# --- Cells ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("cell", "hours"),
    [
        (4, "4"),
        (2.5, "2.5"),
        ("4", "4"),
        ("2,5", "2.5"),
        ("4 soat", "4"),
        (1.333333, "1.33"),
        (time(3, 30), "3.5"),
        (timedelta(hours=4), "4"),
        (12, "12"),
        ("+", "6"),
        ("keldi", "6"),
        ("Келди", "6"),
        ("✓", "6"),
        (True, "6"),
        (0, "0"),
        ("-", "0"),
        ("—", "0"),
        ("й", "0"),
        ("Н", "0"),
        ("н/б", "0"),
        ("yo'q", "0"),
        ("Йўқ", "0"),
        ("kelmadi", "0"),
        (False, "0"),
    ],
)
def test_meaning_of_a_cell(imports: Imports, db: Session, cell: object, hours: str) -> None:
    batch = load(imports, wide(("M-1", DILNOZA, cell, 4)), lesson_hours=6)
    assert (batch.errors, stored(db)) == ([], {("M-1", DILNOZA): {"01.12": hours, "02.12": "4"}})


@pytest.mark.parametrize("cell", [-4, 12.5, 998001234567, "К", "kasal", "4/2", "?", excel_time(2026, 12, 1)])
def test_cell_that_means_no_hours_is_refused(imports: Imports, db: Session, cell: object) -> None:
    batch = load(imports, wide(("M-1", DILNOZA, 4, cell), ("M-1", VALI, 4, 4)))
    assert counts(batch) == (2, 0, 0, 0)
    assert batch.errors == [
        {
            "row": 2,
            "column": "hours",
            "code": "hours_invalid",
            "params": {"sheet": "Davomat", "day": "02.12.2026"},
        }
    ]
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "4"}, ("M-1", VALI): {"01.12": "4", "02.12": "4"}}


def test_empty_cell_is_not_absence(imports: Imports, db: Session) -> None:
    """Nobody has anything on 2 December: there was no lesson. Whoever has a mark was there or was absent."""
    load(imports, wide(("M-1", DILNOZA, 4, None, "н"), ("M-1", VALI, "+", None, None)))
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "4", "03.12": "0"}, ("M-1", VALI): {"01.12": "4"}}


# --- Days -------------------------------------------------------------------------------------------------


def days_of(folder: Path, sheet: str, *rows: Sequence[Any]) -> list[date | None]:
    with open_sheets(save(folder, workbook({sheet: rows}))) as [opened]:
        table = read_table(opened, [spec.patterns for spec in AttendanceImporter.fields])
        assert table
        return [day for _, day in day_columns(table, TODAY)]


STUDENT = ("M-1", DILNOZA, 4, 4, 0)


@pytest.mark.parametrize(
    ("sheet", "title", "header", "expected"),
    [
        ("Varaq", None, excel_time(2026, 12, 5), date(2026, 12, 5)),
        ("Varaq", None, "05.12.2026", date(2026, 12, 5)),
        ("Varaq", None, "Shanba 05.12.2026", date(2026, 12, 5)),
        ("Varaq", None, "5-dekabr 2026", date(2026, 12, 5)),
        ("Varaq", None, "05.12", date(2026, 12, 5)),
        ("Varaq", None, "5-noyabr (payshanba)", date(2026, 11, 5)),
        ("Varaq", None, "25.02", date(2026, 2, 25)),
        ("Dekabr 2025", None, "05.12", date(2025, 12, 5)),
        ("12.2026", None, 5, date(2026, 12, 5)),
        ("2026-12", None, "5", date(2026, 12, 5)),
        ("Dekabr", None, "5 (sh)", date(2026, 12, 5)),
        ("Декабрь 2025", None, 5, date(2025, 12, 5)),
        ("Varaq", "Davomat: 11.2026", 5, date(2026, 11, 5)),
        ("Varaq", "2026-йил ноябрь ойи давомати", 5, date(2026, 11, 5)),
        ("Noyabr", "Davomat, 2026-yil noyabr. Tasdiqlandi: 05.12.2026", 5, date(2026, 11, 5)),
        ("11.2026", "O'qish boshlangan: 15-oktabr 2026", 5, date(2026, 11, 5)),
        # Not clear: no month at all, two of them, or a day that this month does not have.
        ("Varaq", None, 5, None),
        ("Varaq", "Guruh 15.11.2026 da boshlangan", 5, None),
        ("Dekabr", "Noyabr oyi davomati", 5, None),
        ("Noyabr-dekabr", None, 5, None),
        ("Dekabr 2025", "Dekabr 2026", 5, None),
        ("11.2026", None, 31, None),
        ("13.2026", None, 5, None),
        ("12.2026", None, 1.12, None),
        ("12.2026", None, 2026, None),
        ("12.2026", None, "1 2 3", None),
    ],
)
def test_day_above_a_column(
    tmp_path: Path, sheet: str, title: str | None, header: object, expected: date | None
) -> None:
    rows = [("T/r", "Guruh", "F.I.Sh.", header), (1, "M-1", DILNOZA, 4), (2, "M-1", VALI, 0)]
    assert days_of(tmp_path, sheet, *([(title,)] if title else []), *rows) == [expected]


def test_month_in_the_line_above_the_days(tmp_path: Path) -> None:
    rows = [
        ("T/r", "Guruh", "F.I.Sh.", "Noyabr 2026", None, "Dekabr 2026", None),
        (None, None, None, 27, 30, 1, 2),
        (1, "M-1", DILNOZA, 4, 4, 0, 4),
    ]
    assert days_of(tmp_path, "Davomat", *rows) == [
        date(2026, 11, 27),
        date(2026, 11, 30),
        date(2026, 12, 1),
        date(2026, 12, 2),
    ]


def test_lesson_numbers_below_a_date_are_added_up(imports: Imports, db: Session) -> None:
    rows = [
        ("T/r", "Guruh", "F.I.Sh.", "01.12.2026", None, "02.12.2026", None),
        (None, None, None, 1, 2, 1, 2),
        (1, "M-1", DILNOZA, 2, 2, "-", 2),
        (2, "M-1", VALI, 2, None, 2, "?"),
    ]
    batch = load(imports, workbook({"12.2026": rows}))
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "4", "02.12": "2"}, ("M-1", VALI): {"01.12": "2"}}
    assert errors(batch) == [(4, "hours_invalid", "02.12.2026")]


@pytest.mark.parametrize(
    ("title", "month"),
    [
        ("Davr: 01.11.2026 – 30.11.2026", 11),
        ("01.11.2026-30.11.2026", 11),
        ("2026-11-01 / 2026-11-30", 11),
        ("01.11.2026 – 31.12.2026", None),
        ("22.11.2026", None),  # the day on which the file was made
    ],
)
def test_month_of_a_period_in_the_title(tmp_path: Path, title: str, month: int | None) -> None:
    found = days_of(tmp_path, "Davomat", (title,), ("Guruh", "F.I.Sh.", 1, 2, 3), ("M-1", DILNOZA, 4, 4, 4))
    assert found == ([date(2026, month, day) for day in (1, 2, 3)] if month else [None] * 3)


def test_sheet_without_a_month_is_an_error(imports: Imports, db: Session) -> None:
    header = ("Guruh", "F.I.Sh.", 1, 2, 3)
    batch = load(imports, workbook({"Varaq": [header, STUDENT], "12.2026": [header, STUDENT]}))
    assert (counts(batch), errors(batch)) == ((1, 0, 0, 1), [(1, "month_unknown", None)])
    assert (batch.summary["sheets"], batch.summary["skipped_sheets"]) == (["12.2026"], ["Varaq"])
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "4", "02.12": "4", "03.12": "0"}}

    alone = load(imports, workbook({"Varaq": [header, STUDENT]}))
    assert (alone.status, alone.summary["code"]) == (ImportStatus.FAILED, "all_rows_failed")
    assert errors(alone) == [(1, "month_unknown", None)]


def test_useless_day_columns_are_named_once(imports: Imports, db: Session) -> None:
    """Attendance cannot be known in advance: a table filled in up to the end of the month is not proof."""
    rows = (("M-1", DILNOZA, 4, 4, 4), ("M-1", VALI, 4, 4, None))
    batch = load(imports, wide(*rows, days=("22.12.2026", "23.12.2026", "31.11.2026")))
    assert errors(batch) == [(1, "day_in_future", "23.12.2026"), (1, "date_invalid", "31.11.2026")]
    assert stored(db) == {("M-1", DILNOZA): {"22.12": "4"}, ("M-1", VALI): {"22.12": "4"}}


def test_long_row_with_a_wrong_day(imports: Imports, db: Session) -> None:
    batch = load(
        imports,
        long(
            ("M-1", DILNOZA, DAYS[0], 4),
            ("M-1", DILNOZA, "31.11.2026", 4),
            ("M-1", DILNOZA, "23.12.2026", 4),
            ("M-1", DILNOZA, None, None),
            ("M-1", DILNOZA, DAYS[1], "?"),
        ),
    )
    assert counts(batch) == (1, 0, 1, 3)
    assert errors(batch) == [
        (3, "date_invalid", None),
        (4, "day_in_future", None),
        (6, "hours_invalid", "02.12.2026"),
    ]
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "4"}}


# --- Whose hours ------------------------------------------------------------------------------------------


@pytest.fixture
def massage(db: Session) -> int:
    course = make_course(db, "Massaj")
    db.commit()
    return course.id


def group_sheet(code: str = "M-1", direction: str = "Massaj") -> Rows:
    return [("Guruh", "Yo'nalish"), (code, direction)]


def with_group(*rows: Sequence[Any], code: str = "M-1") -> bytes:
    """Attendance of 1 December together with the course of the group."""
    return workbook({"Guruhlar": group_sheet(code), "Davomat": [("Guruh", "F.I.Sh.", DAYS[0]), *rows]})


def owner(db: Session, group: str = "M-1") -> int:
    """The only citizen with hours in the group."""
    query = select(Attendance.citizen_id).join(Attendance.group).where(VoucherGroup.code == group)
    return db.scalars(query).one()


def test_new_student_is_added_completely(imports: Imports, db: Session, massage: int) -> None:
    batch = load(imports, with_group(("M-1", "КАРИМОВА  Дилноза Алишер қизи", 4)))
    [citizen] = db.scalars(select(VoucherCitizen))
    group = db.scalars(select(VoucherGroup)).one()
    assert {column.name: getattr(citizen, column.name) for column in VoucherCitizen.__table__.columns} == {
        "id": citizen.id,
        "row_key": citizen.row_key,
        "origin": CitizenOrigin.ATTENDANCE,
        "raw_name": "КАРИМОВА Дилноза Алишер қизи",
        "full_name": DILNOZA,
        "last_name": "Karimova",
        "first_name": "Dilnoza",
        "middle_name": "Alisher qizi",
        "name_key": "dilnuza karimuva",
        "name_level": NameLevel.FULL,
        "application_no": None,
        "phones": [],
        "raw_district": None,
        "district_id": None,
        "institution": None,
        "is_ours": True,
        "raw_direction": "Massaj",
        "course_id": massage,
        "raw_status": None,
        "status_code": None,
        "added_on": None,
        "voucher_on": None,
        "is_active": True,
        "group_id": group.id,
        "import_batch_id": batch.id,
        "created_at": citizen.created_at,
        "updated_at": citizen.updated_at,
    }
    hours = db.scalars(select(Attendance)).one()
    assert (hours.citizen_id, hours.import_batch_id) == (citizen.id, batch.id)
    assert (batch.summary["new_students"], counts(batch)) == (1, (2, 0, 0, 0))


@pytest.mark.parametrize(
    "typed", [DILNOZA, "Каримова Дилноза Алишер кизи", "Karimova Dilnoza", "Karimova Dilnoza Alisherovna"]
)
def test_student_is_found_in_the_group(imports: Imports, db: Session, typed: str) -> None:
    group = make_group(db, "МАС-01")
    citizen = make_citizen(db, group_id=group.id)
    make_citizen(db, "Каримова Дилноза Анвар қизи", group_id=make_group(db, "MAS-02").id)
    db.commit()
    batch = load(imports, wide(("mas 01", typed, 4)))
    assert (batch.summary["new_students"], batch.summary["new_groups"]) == (0, 0)
    assert owner(db, "МАС-01") == citizen.id


def test_other_father_is_another_person(imports: Imports, db: Session) -> None:
    make_citizen(db, group_id=make_group(db, "M-1").id)
    db.commit()
    batch = load(imports, wide(("M-1", "Karimova Dilnoza Anvar qizi", 4)))
    assert batch.summary["new_students"] == 1
    assert stored(db) == {("M-1", "Karimova Dilnoza Anvar qizi"): {"01.12": "4"}}


def test_name_without_a_surname(imports: Imports, db: Session) -> None:
    """Only the same incomplete name is the same person."""
    first = load(imports, wide(("M-1", "Dilnoza", 4), ("M-1", "Dilnoza Alisher qizi", 2)))
    assert first.summary["new_students"] == 2
    again = load(imports, wide(("M-1", "Дилноза", 4), ("M-1", "Dilnoza Alisher qizi", 2)))
    assert (again.summary["new_students"], again.rows_skipped) == (0, 2)


@pytest.mark.parametrize(
    ("citizen", "typed", "joins"),
    [
        pytest.param({"course": "same"}, "Karimova Dilnoza", True, id="same course"),
        pytest.param({"course": "other"}, DILNOZA, False, id="other course"),
        pytest.param({"course": None}, DILNOZA, True, id="unknown course, same father"),
        pytest.param({"course": None}, "Karimova Dilnoza", False, id="unknown course, no father"),
        pytest.param({"course": "same", "group": "M-9"}, DILNOZA, True, id="from another group"),
        pytest.param({"course": "same", "group": "M-9"}, "Karimova Dilnoza", False, id="group, no father"),
        pytest.param({"course": "same", "is_active": False}, DILNOZA, False, id="gone from the list"),
        pytest.param({"course": "same", "is_ours": False}, DILNOZA, False, id="other institution"),
    ],
)
def test_student_not_yet_in_the_group(
    imports: Imports, db: Session, massage: int, citizen: dict[str, Any], typed: str, joins: bool
) -> None:
    courses = {"same": massage, "other": make_course(db, "SMM").id, None: None}
    values: dict[str, Any] = {"course_id": courses[citizen.pop("course")]}
    if code := citizen.pop("group", None):
        values["group_id"] = make_group(db, code).id
    known = make_citizen(db, **values, **citizen)
    db.commit()
    batch = load(imports, with_group(("M-1", typed, 4)))
    assert (owner(db) == known.id, batch.summary["new_students"]) == (joins, 0 if joins else 1)


def test_application_number_settles_whose_hours(imports: Imports, db: Session) -> None:
    group = make_group(db, "M-1")
    make_citizen(db, group_id=group.id, application_no="S-1")
    second = make_citizen(db, group_id=group.id, application_no="S-2")
    make_citizen(db, SAID, application_no="-")
    db.commit()
    header = ("Guruh", "Ariza raqami", "F.I.Sh.", DAYS[0])
    rows = (("M-1", "s-2", "Karimova D.", 4), ("M-2", None, VALI, 2))
    load(imports, workbook({"Davomat": [header, *rows]}))
    assert owner(db) == second.id
    assert ("M-2", VALI) in stored(db)


def test_number_that_belongs_to_somebody_else(imports: Imports, db: Session, massage: int) -> None:
    """The numbers have slipped by a line: everybody would get the hours of the neighbour."""
    group = make_group(db, "M-1", course_id=massage)
    people = {"A-1": DILNOZA, "A-2": VALI, "A-3": SAID}
    for number, name in people.items():
        make_citizen(db, name, application_no=number, group_id=group.id, course_id=massage)
    db.commit()
    header = ("Guruh", "Ariza raqami", "F.I.Sh.", *DAYS[:1])
    right = xlsx(header, *(("M-1", number, name, 4) for number, name in people.items()))
    assert counts(load(imports, right)) == (3, 0, 0, 0)
    slipped = [("A-2", DILNOZA), ("A-3", VALI), ("A-1", "Karimva Dilnoza")]
    batch = load(imports, xlsx(header, *(("M-1", number, name, 2) for number, name in slipped)))
    assert counts(batch) == (0, 1, 0, 2)
    assert errors(batch) == [(2, "number_of_another", None), (3, "number_of_another", None)]
    # Of the refused rows nobody can say whose they are: these people keep what they have.
    assert stored(db) == {
        ("M-1", name): {"01.12": hours} for name, hours in ((DILNOZA, "2"), (VALI, "4"), (SAID, "4"))
    }


def test_new_student_whose_name_differs_by_a_letter(imports: Imports, db: Session, massage: int) -> None:
    """Two people or one letter: only the owner can tell, and the counter of new students says too little."""
    group = make_group(db, "M-1", course_id=massage)
    make_citizen(db, DILNOZA, group_id=group.id, course_id=massage)
    make_citizen(db, SAID, group_id=make_group(db, "M-2").id)
    db.commit()
    rows = [("M-1", name, 4, None, None) for name in ("Karimva Dilnoza Alisher qizi", VALI, "Umarov Sayd")]
    batch = load(imports, wide(*rows))
    assert batch.summary["new_students"] == 3
    assert errors(batch) == [(2, "similar_student", None)]


def test_namesakes_in_the_list_when_no_course_proves_it(imports: Imports, db: Session, massage: int) -> None:
    """The rule is right to keep them apart, but the owner has to hear about it and what helps."""
    names = ("Karimova Dilnoza", "Aliyev Vali")
    people = xlsx(("F.I.Sh.", "Yo'nalish"), *((name, "Massaj") for name in names))

    def load_list() -> None:
        batch = imports.upload(people, kind=ImportKind.VOUCHER, remap=True).batch
        assert imports.run(imports.agree(batch)).status == ImportStatus.DONE

    load_list()
    lessons = [("M-1", name, 4, 4, 4) for name in (*names, "Umarov Said")]
    batch = load(imports, wide(*lessons))
    assert (batch.summary["new_students"], batch.summary["maybe_doubled"]) == (3, 2)
    assert len(students(db)) == 3  # two names stand there twice

    batch = load(
        imports, workbook({"Guruhlar": group_sheet(), "Davomat": [("Guruh", "F.I.Sh.", *DAYS), *lessons]})
    )
    assert batch.summary["maybe_doubled"] == 0
    load_list()
    rows = db.scalars(select(VoucherCitizen).order_by(VoucherCitizen.id)).all()
    assert [(row.raw_name, row.origin) for row in rows if row.is_active] == [
        *((name, CitizenOrigin.VOUCHER) for name in names),
        ("Umarov Said", CitizenOrigin.ATTENDANCE),
    ]


@pytest.mark.parametrize(
    "better",
    [{"status_code": VoucherStatus.OQIYAPTI}, {"is_active": True, "status_code": VoucherStatus.RAD_ETILGAN}],
)
def test_likelier_one_of_two_applications(imports: Imports, db: Session, better: dict[str, Any]) -> None:
    """Whoever studies does so with the application that is still in the list and was not refused."""
    group = make_group(db, "M-1")
    worse: dict[str, Any] = {"is_active": "is_active" not in better, "status_code": VoucherStatus.RAD_ETILGAN}
    make_citizen(db, group_id=group.id, **worse)
    right = make_citizen(db, group_id=group.id, **better)
    db.commit()
    load(imports, wide(("M-1", DILNOZA, 4)))
    assert owner(db) == right.id


def test_second_application_for_the_same_course(imports: Imports, db: Session, massage: int) -> None:
    """The first one belongs to the group that the person has left, the second one is still free."""
    make_citizen(db, course_id=massage, group_id=make_group(db, "M-9").id)
    second = make_citizen(db, course_id=massage)
    db.commit()
    load(imports, with_group(("M-1", DILNOZA, 4)))
    assert owner(db) == second.id


def test_hours_of_people_who_are_gone_from_the_list(imports: Imports, db: Session) -> None:
    """The list decides who counts. The hours are kept, and the result says why the group looks smaller."""
    gone = make_citizen(db, group_id=make_group(db, "M-1").id, is_active=False)
    db.commit()
    batch = load(imports, wide(("M-1", DILNOZA, 4), ("M-1", VALI, 4)))
    assert (batch.summary["not_in_list"], batch.summary["new_students"]) == (1, 1)
    assert students(db) == {DILNOZA: ("M-1", False), VALI: ("M-1", True)}
    assert db.scalars(select(Attendance.hours).where(Attendance.citizen_id == gone.id)).all() == [Decimal(4)]


def test_namesakes_that_cannot_be_told_apart_are_refused(imports: Imports, db: Session, massage: int) -> None:
    group = make_group(db, "M-1")
    make_citizen(db, group_id=group.id)
    make_citizen(db, "Karimova Dilnoza Anvar qizi", group_id=group.id)
    for _ in range(2):
        make_citizen(db, VALI, course_id=massage)
    db.commit()
    rows = (("M-1", "Karimova Dilnoza", 4), ("M-1", VALI, 4), ("M-1", DILNOZA, 2))
    batch = load(imports, with_group(*rows))
    assert batch.rows_error == 2
    assert errors(batch) == [(2, "student_ambiguous", None), (3, "student_ambiguous", None)]
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "2"}}


def test_student_twice_in_one_sheet_is_refused(imports: Imports, db: Session) -> None:
    """Two rows would double the hours. In different sheets they are two subjects or two months."""
    rows = [("Guruh", "F.I.Sh.", DAYS[0]), ("M-1", DILNOZA, 2), ("M-1", "Karimova Dilnoza", "?")]
    batch = load(imports, workbook({"Nazariya": rows, "Amaliyot": rows[:2]}))
    assert counts(batch) == (2, 0, 0, 1)
    assert errors(batch) == [
        (3, "hours_invalid", "01.12.2026"),
        (3, "student_repeated", None),
        (None, "same_days_twice", None),  # or is one of the sheets a copy?
    ]
    assert batch.errors[2]["params"] == {"sheet": "Amaliyot"}
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "4"}}


def test_two_spellings_in_one_sheet_are_not_added_up(imports: Imports, db: Session) -> None:
    """The name key makes no difference between them, but they are perhaps two people."""
    names = ("Normatova Lola Vali qizi", "Nurmatova Lola Vali qizi", "НОРМАТОВА Лола Вали қизи")
    batch = load(imports, long(*(("M-1", name, DAYS[0], 2) for name in names)))
    assert (counts(batch), errors(batch)) == ((2, 0, 0, 1), [(3, "student_repeated", None)])
    assert stored(db) == {("M-1", names[0]): {"01.12": "4"}}


def test_exact_spelling_tells_namesakes_apart(imports: Imports, db: Session) -> None:
    group = make_group(db, "M-1")
    citizens = [
        make_citizen(db, f"{name} Lola Vali qizi", group_id=group.id) for name in ("Normatova", "Nurmatova")
    ]
    db.commit()
    batch = load(imports, wide(*(("M-1", citizen.raw_name, 4) for citizen in reversed(citizens))))
    assert (counts(batch), batch.summary["new_students"]) == ((2, 0, 0, 0), 0)
    assert len(stored(db)) == 2


def test_two_lessons_of_one_day_are_added_up(imports: Imports, db: Session) -> None:
    rows = [("M-1", DILNOZA, DAYS[0], hours) for hours in (2, "2")]
    batch = load(imports, long(*rows, ("M-1", VALI, DAYS[0], 10), ("M-1", VALI, DAYS[0], 5)))
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "4"}}
    assert errors(batch) == [(5, "hours_invalid", "01.12.2026")]  # nobody learns 15 hours a day


def test_copy_of_a_sheet_does_not_double_the_hours(imports: Imports, db: Session) -> None:
    """Google Sheets calls it "Dekabr (2)". The same days with other marks are a second subject."""
    rows = [("Guruh", "F.I.Sh.", *DAYS), ("M-1", DILNOZA, 2, 2, 0), ("M-1", VALI, 2, None, 2), ("M-1", SAID)]
    other = [rows[0], ("M-1", DILNOZA, 2, None, None)]
    batch = load(imports, workbook({"Dekabr": rows, "Dekabr (2)": rows, "Amaliyot": other}))
    assert stored(db) == {
        ("M-1", DILNOZA): {"01.12": "4", "02.12": "2", "03.12": "0"},
        ("M-1", VALI): {"01.12": "2", "03.12": "2"},
    }
    assert counts(batch) == (4, 0, 3, 0)
    assert [(error["code"], error["params"]["sheet"]) for error in batch.errors] == [
        ("sheet_copied", "Dekabr (2)"),
        ("same_days_twice", "Amaliyot"),
    ]


def test_two_subjects_are_no_copies_of_each_other(imports: Imports, db: Session) -> None:
    """Whoever is ill misses both lessons of the day, so the marks are the same. Only the names tell it."""
    rows = [("Guruh", "F.I.Sh.", *DAYS), ("M-1", DILNOZA, 2, 2, 2), ("M-1", VALI, 2, 0, 2)]
    batch = load(imports, workbook({"Nazariya": rows, "Amaliyot": rows, "Amaliyot nusxa": rows}))
    assert held(db) == {"M-1": Decimal(12)}
    assert [(error["code"], error["params"]["sheet"]) for error in batch.errors] == [
        ("sheet_copied", "Amaliyot nusxa"),
        ("same_days_twice", "Amaliyot"),
    ]


def test_journal_without_a_single_mark(imports: Imports, db: Session) -> None:
    """Only absences are marked and there were none: the result says why nothing was found."""
    batch = load(imports, wide(("M-1", DILNOZA), ("M-1", VALI)))
    assert (counts(batch), errors(batch)) == ((0, 0, 2, 0), [(1, "only_absences", None)])


@pytest.mark.parametrize("day", ["01.12.1026", "01.12.1926"])
def test_lesson_of_another_century_is_a_typing_error(imports: Imports, db: Session, day: str) -> None:
    """Its hours would count for the whole group, which would then seem to be further than it is."""
    batch = load(
        imports, long(("M-1", DILNOZA, DAYS[0], 4), ("M-1", VALI, DAYS[0], 4), ("M-1", VALI, day, 4))
    )
    assert (counts(batch), errors(batch)) == ((2, 0, 0, 1), [(4, "date_invalid", None)])
    assert held(db) == {"M-1": Decimal(4)}


def test_journal_that_marks_only_absences(imports: Imports, db: Session) -> None:
    """An empty cell means that there was no lesson, so nobody of this group has a single hour."""
    batch = load(imports, wide(("M-1", DILNOZA, "й", None, "-"), ("M-1", VALI, None, "0", None)))
    assert (counts(batch), errors(batch)) == ((2, 0, 0, 0), [(1, "only_absences", None)])
    assert held(db) == {"M-1": Decimal(0)}
    assert errors(load(imports, wide(("M-1", DILNOZA, "й", None, "+")))) == []


# --- Uploading again --------------------------------------------------------------------------------------

DECEMBER = wide(("M-1", DILNOZA, 4, 4, 4), ("M-1", VALI, 4, 0, 4), ("M-2", SAID, 4, 4, 4))


@pytest.mark.parametrize("removed", [0, 1, 2])
def test_removed_day_takes_its_hours_along(imports: Imports, db: Session, removed: int) -> None:
    load(imports, DECEMBER)
    left = [index for index in range(3) if index != removed]
    rows = [("M-1", DILNOZA, 4, 4), ("M-1", VALI, 4, 4), ("M-2", SAID, 4, 4)]
    batch = load(imports, wide(*rows, days=[DAYS[index] for index in left]))
    expected = {f"0{index + 1}.12": "4" for index in left}
    assert stored(db) == {("M-1", DILNOZA): expected, ("M-1", VALI): expected, ("M-2", SAID): expected}
    assert batch.summary["days_removed"] == 3
    assert held(db) == {"M-1": Decimal(8), "M-2": Decimal(8)}


@pytest.mark.parametrize("options", [{}, {"full_snapshot": False}])
def test_emptied_day_takes_its_hours_along(imports: Imports, db: Session, options: dict[str, bool]) -> None:
    """Also when the file is only a part: an empty cell is a statement about that day."""
    load(imports, DECEMBER)
    rows = (("M-1", DILNOZA, 4, None, 4), ("M-1", VALI, 4, None, 4), ("M-2", SAID, 4, 4, 4))
    batch = load(imports, wide(*rows), **options)
    assert stored(db) == {
        ("M-1", DILNOZA): {"01.12": "4", "03.12": "4"},
        ("M-1", VALI): {"01.12": "4", "03.12": "4"},
        ("M-2", SAID): {"01.12": "4", "02.12": "4", "03.12": "4"},
    }
    assert counts(batch) == (0, 2, 1, 0)
    assert held(db) == {"M-1": Decimal(8), "M-2": Decimal(12)}


def test_changed_and_added_days(imports: Imports, db: Session) -> None:
    load(imports, DECEMBER)
    rows = (("M-1", DILNOZA, 2, 4, 4, None), ("M-1", VALI, 4, 0, 4, 4), ("M-2", SAID, 4, 4, 4, None))
    batch = load(imports, wide(*rows, days=(*DAYS, "04.12.2026")))
    assert counts(batch) == (0, 2, 1, 0)
    assert [batch.summary[f"days_{what}"] for what in ("new", "updated", "removed")] == [1, 1, 0]
    in_file = Attendance.import_batch_id == batch.id
    changed = db.scalars(select(Attendance).where(in_file).order_by(Attendance.day)).all()
    assert [f"{row.day:%d.%m} {row.hours:f}" for row in changed] == ["01.12 2.00", "04.12 4.00"]


def test_other_months_and_groups_stay(imports: Imports, db: Session) -> None:
    load(imports, wide(("M-1", DILNOZA, 4, 4), ("M-2", VALI, 4, 4), days=("27.11.2026", "01.12.2026")))
    batch = load(imports, wide(("M-1", DILNOZA, 2), days=("02.12.2026",)))
    assert stored(db) == {
        ("M-1", DILNOZA): {"27.11": "4", "02.12": "2"},
        ("M-2", VALI): {"27.11": "4", "01.12": "4"},
    }
    assert counts(batch) == (1, 0, 0, 0)  # the row has nothing but a new day
    assert held(db) == {"M-1": Decimal(6), "M-2": Decimal(8)}


def test_part_of_a_month_only_adds(imports: Imports, db: Session) -> None:
    load(imports, long(("M-1", DILNOZA, DAYS[0], 4), ("M-1", VALI, DAYS[0], 4), ("M-1", VALI, DAYS[1], 4)))
    part = long(("M-1", DILNOZA, DAYS[2], 4), ("M-1", VALI, DAYS[1], None))
    batch = load(imports, part, full_snapshot=False)
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "4", "03.12": "4"}, ("M-1", VALI): {"01.12": "4"}}
    assert (counts(batch), batch.summary["left_out"]) == ((1, 1, 0, 0), 0)


def test_a_week_is_not_taken_for_the_whole_month(imports: Imports, db: Session) -> None:
    """The answer "yes, it is complete" is remembered, but this file would wipe out the week before."""
    names = [f"{surname} Lola Vali qizi" for surname in ("Aliyeva", "Karimova", "Rahimova", "Umarova")]
    weeks = [[date(2026, 12, first + number) for number in range(6)] for first in (1, 7)]
    first, second = (wide(*(("M-1", name, *[4] * 6) for name in names), days=days) for days in weeks)
    load(imports, first)
    batch = imports.run(imports.upload(second, kind=ImportKind.ATTENDANCE).batch)
    assert batch.status == ImportStatus.NEEDS_MAPPING
    assert batch.summary == {"code": "looks_partial", "params": {"missing": 24, "stored": 24}}
    assert held(db) == {"M-1": Decimal(24)}

    done = imports.run(imports.agree(batch))  # the careful answer is suggested now
    assert (counts(done), done.summary["days_removed"]) == ((4, 0, 0, 0), 0)
    assert held(db) == {"M-1": Decimal(48)}


def test_one_removed_day_of_many_needs_no_question(imports: Imports, db: Session) -> None:
    names = [f"{surname}a Lola Vali qizi" for surname in SURNAMES[:25]]
    days = [date(2026, 12, number) for number in range(1, 7)]
    load(imports, wide(*(("M-1", name, *[4] * 6) for name in names), days=days))
    shorter = wide(*(("M-1", name, *[4] * 5) for name in names), days=days[:5])
    batch = imports.run(imports.upload(shorter, kind=ImportKind.ATTENDANCE).batch)
    assert (counts(batch), batch.summary["days_removed"]) == ((0, 0, 25, 0), 25)
    assert held(db) == {"M-1": Decimal(20)}


@pytest.mark.parametrize(
    "refused",
    [
        pytest.param((None, VALI, DAYS[1], 4), id="no group"),
        pytest.param(("M-1", None, DAYS[1], 4), id="no name"),
        pytest.param(("M-1", VALI, "31.11.2026", 4), id="wrong day"),
        pytest.param(("M-1", VALI, DAYS[1], "?"), id="wrong hours"),
    ],
)
def test_refused_row_takes_nothing_away(imports: Imports, db: Session, refused: Sequence[Any]) -> None:
    """Hours are not wrong because the new file has a mistake in the row that repeats them."""
    load(imports, long(("M-1", DILNOZA, DAYS[0], 4), ("M-1", VALI, DAYS[1], 4)))
    batch = load(imports, long(("M-1", DILNOZA, DAYS[0], 4), refused))
    assert (batch.rows_error, batch.summary["left_out"]) == (1, 0)
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "4"}, ("M-1", VALI): {"02.12": "4"}}
    assert students(db)[VALI] == ("M-1", True)


def test_row_without_a_name_takes_nobody_out_of_the_group(imports: Imports, db: Session) -> None:
    """It may be the row of the very student who is missing."""
    load(imports, wide(("M-1", DILNOZA, 4), ("M-1", VALI, None)))
    batch = load(imports, wide(("M-1", DILNOZA, 4), ("M-1", None, 4)))
    assert (batch.rows_error, batch.summary["left_out"]) == (1, 0)
    assert students(db)[VALI] == ("M-1", True)


def test_unreadable_cell_keeps_the_stored_hours(imports: Imports, db: Session) -> None:
    load(imports, DECEMBER)
    batch = load(imports, wide(("M-1", DILNOZA, "?", None, 4), ("M-1", VALI, 4, 0, 4)))
    assert stored(db)["M-1", DILNOZA] == {"01.12": "4", "03.12": "4"}
    assert counts(batch) == (0, 1, 1, 0)


@pytest.mark.parametrize("seed", range(4))
def test_after_any_corrections_the_last_files_are_right(imports: Imports, db: Session, seed: int) -> None:
    """Random files of both shapes against the rule in its plainest form: replace the months of the groups."""
    rng = random.Random(seed)
    calendar = [date(2026, 11, 16) + timedelta(days=number) for number in range(30)]
    names = [f"{surname} Lola Vali qizi" for surname in ("Aliyeva", "Karimova", "Rahimova", "Umarova")]
    known: dict[tuple[str, str, date], int] = {}
    for _ in range(6):
        given = {
            (group, name, day): rng.choice((0, 2, 4))
            for day in sorted(rng.sample(calendar, 6))
            for group in rng.sample(("M-1", "M-2", "S-1"), 2)
            for name in rng.sample(names, 3)
        }
        # A table with a column per day speaks about every group in it, a list only about what it names.
        is_wide = rng.random() < 0.5
        covered = {(group, day.month) for group, _, day in given}
        if is_wide:
            covered = set(product({group for group, _ in covered}, {month for _, month in covered}))
        others = [key for key in known if (key[0], key[2].month) not in covered]
        known = {key: known[key] for key in others} | given
        days = sorted({day for _, _, day in given})
        rows = [
            (group, name, *(given.get((group, name, day)) for day in days))
            for group, name in sorted({(group, name) for group, name, _ in given})
        ]
        in_long_shape = [(*key, hours) for key, hours in given.items()]
        batch = load(imports, wide(*rows, days=days) if is_wide else long(*in_long_shape))
        assert batch.errors == []
        expected: Hours = defaultdict(dict)
        for (group, name, day), hours in sorted(known.items()):
            expected[group, name][f"{day:%d.%m}"] = str(hours)
        assert stored(db) == expected


# --- Students come and go ---------------------------------------------------------------------------------


def test_corrected_name_leaves_no_empty_student_behind(imports: Imports, db: Session) -> None:
    """Without a lesson, the wrong spelling would be listed as not admitted to the exam."""
    load(imports, wide(("M-1", "Karmova Dilnoza Alisher qizi", 4), ("M-1", VALI, 4)))
    batch = load(imports, wide(("M-1", DILNOZA, 4), ("M-1", VALI, 4)))
    assert (batch.summary["new_students"], batch.summary["left_out"]) == (1, 1)
    assert students(db) == {
        "Karmova Dilnoza Alisher qizi": (None, False),
        VALI: ("M-1", True),
        DILNOZA: ("M-1", True),
    }
    back = load(imports, wide(("M-1", "Karmova Dilnoza Alisher qizi", 4), ("M-1", VALI, 4)))
    assert (back.summary["new_students"], back.summary["left_out"]) == (0, 1)
    assert students(db)["Karmova Dilnoza Alisher qizi"] == ("M-1", True)
    assert students(db)[DILNOZA] == (None, False)


def test_student_with_older_lessons_stays(imports: Imports, db: Session) -> None:
    load(imports, wide(("M-1", DILNOZA, 4, 4), ("M-1", VALI, 4, 4), days=("27.11.2026", DAYS[0])))
    batch = load(imports, wide(("M-1", DILNOZA, 4)))
    assert batch.summary["left_out"] == 0
    assert students(db) == {DILNOZA: ("M-1", True), VALI: ("M-1", True)}


def test_citizen_of_another_institution_loses_the_hours(imports: Imports, db: Session) -> None:
    """The voucher list was corrected: the person of that name who studies here is somebody else."""
    group = make_group(db, "M-1")
    other = make_citizen(db, is_ours=False)
    db.add(Attendance(citizen_id=other.id, group_id=group.id, day=date(2026, 12, 1), hours=Decimal(4)))
    db.commit()
    batch = load(imports, wide(("M-1", DILNOZA, 2)))
    assert (batch.summary["new_students"], batch.summary["days_removed"]) == (1, 1)
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "2"}}
    assert owner(db) != other.id


def test_citizen_of_the_voucher_list_without_attendance_stays(imports: Imports, db: Session) -> None:
    """The list says who is in the group. One who never came is exactly whom the panel has to show."""
    group = make_group(db, "M-1")
    make_citizen(db, VALI, group_id=group.id)
    make_citizen(db, DILNOZA)
    db.commit()
    load(imports, wide(("M-1", DILNOZA, 4), ("M-1", SAID, 4)))
    batch = load(imports, wide(("M-1", SAID, 4)))
    assert batch.summary["left_out"] == 1
    assert students(db) == {VALI: ("M-1", True), DILNOZA: (None, True), SAID: ("M-1", True)}


def test_student_listed_without_hours_is_in_the_group(imports: Imports, db: Session) -> None:
    make_citizen(db, VALI)
    db.commit()
    rows = (("M-1", DILNOZA, None), ("M-1", VALI, None), ("M-1", SAID, 4))
    assert counts(load(imports, wide(*rows))) == (2, 1, 0, 0)
    assert students(db) == {VALI: ("M-1", True), DILNOZA: ("M-1", True), SAID: ("M-1", True)}
    assert counts(load(imports, wide(*rows))) == (0, 0, 3, 0)
    assert load(imports, wide(rows[2])).summary["left_out"] == 1


def test_student_changes_the_group(imports: Imports, db: Session) -> None:
    """The present group is the one with the latest lesson; the old hours stay with the old group."""
    rows = (("M-2", DILNOZA, None, 4), ("M-1", DILNOZA, 4, None))
    load(imports, wide(*rows, days=("27.11.2026", DAYS[0])))
    assert students(db) == {DILNOZA: ("M-2", True)}
    assert stored(db) == {("M-1", DILNOZA): {"27.11": "4"}, ("M-2", DILNOZA): {"01.12": "4"}}
    # An older file does not move anybody back, a newer one of a third group does.
    load(imports, wide(("M-1", DILNOZA, 2), days=("27.11.2026",)))
    assert students(db) == {DILNOZA: ("M-2", True)}
    load(imports, wide(("M-3", DILNOZA, 4), days=(DAYS[1],)))
    assert students(db) == {DILNOZA: ("M-3", True)}


def test_student_was_listed_in_the_wrong_group(imports: Imports, db: Session) -> None:
    load(imports, wide(("M-1", DILNOZA, 4), ("M-1", VALI, 4), ("M-2", SAID, 4)))
    batch = load(imports, wide(("M-1", VALI, 4), ("M-2", DILNOZA, 4), ("M-2", SAID, 4)))
    assert (batch.summary["new_students"], batch.summary["left_out"]) == (0, 0)
    assert students(db) == {DILNOZA: ("M-2", True), VALI: ("M-1", True), SAID: ("M-2", True)}
    assert stored(db) == {
        (group, name): {"01.12": "4"} for group, name in (("M-1", VALI), ("M-2", DILNOZA), ("M-2", SAID))
    }


def test_group_of_the_voucher_list_is_believed_until_lessons_disagree(imports: Imports, db: Session) -> None:
    """The list says M-9, where nothing has been held yet: perhaps the student has just been moved there."""
    make_citizen(db, group_id=make_group(db, "M-9").id)
    db.commit()
    load(imports, wide(("M-1", DILNOZA, 4)))
    assert students(db) == {DILNOZA: ("M-9", True)}


# --- Hours of a group -------------------------------------------------------------------------------------


def test_held_hours_are_the_longest_attendance_of_every_day(imports: Imports, db: Session) -> None:
    """1 December: 4 of 4 and 2. 2 December: nobody came. 3 December: 3 is all that is proven."""
    load(imports, wide(("M-1", DILNOZA, 4, 0, 3), ("M-1", VALI, 2, 0, 2)))
    assert held(db) == {"M-1": Decimal(7)}


def test_held_hours_given_by_the_file_win(imports: Imports, db: Session) -> None:
    def content(held_hours: object) -> bytes:
        groups = [("Guruh", "Rejadagi soat", "O'tilgan soat"), ("M-1", 100, held_hours)]
        return workbook({"Guruhlar": groups, "Davomat": [("Guruh", "F.I.Sh.", DAYS[0]), ("M-1", DILNOZA, 4)]})

    first = load(imports, content(64))
    group = db.scalars(select(VoucherGroup)).one()
    assert [group.planned_hours, group.held_hours] == [Decimal(100), Decimal(64)]
    assert group.import_batch_id == first.id
    second = load(imports, content(None))
    assert held(db) == {"M-1": Decimal(4)}  # not given: counted from the attendance
    assert (counts(second), group.import_batch_id) == ((0, 0, 2, 0), second.id)


def test_held_hours_may_exceed_the_plan(imports: Imports, db: Session) -> None:
    """124 of 120 hours is a mistake in the file that has to be seen, not hidden."""
    days = [date(2026, 11, 1) + timedelta(days=number) for number in range(31)]
    load(imports, long(*(("M-1", DILNOZA, day, 4) for day in days)))
    group = db.scalars(select(VoucherGroup)).one()
    assert [group.planned_hours, group.held_hours] == [Decimal(120), Decimal(124)]


def test_facts_of_a_group_are_completed_not_erased(imports: Imports, db: Session, massage: int) -> None:
    make_group(db, "M-1", raw_direction="Massaj", course_id=massage, starts_on=date(2026, 11, 2))
    db.commit()
    header = ("Guruh", "Yo'nalish", "Boshlangan sana", "Tugash sanasi", "Rejadagi soat")
    rows = (
        ("M-1", "Uqalash", "?", "15.01.2027", -5),
        ("M-1", "SMM", "01.12.2026", None, 50),
        (None, "SMM", "01.12.2026", None, 50),
    )
    batch = load(imports, workbook({"Guruhlar": [header, *rows]}))
    group = db.scalars(select(VoucherGroup)).one()
    db.refresh(group)
    assert (group.raw_direction, group.course_id, group.starts_on, group.ends_on, group.planned_hours) == (
        "Massaj",
        massage,
        date(2026, 11, 2),
        date(2027, 1, 15),
        Decimal(120),
    )
    assert counts(batch) == (0, 1, 1, 1)
    assert [(error["row"], error["code"], error["column"]) for error in batch.errors] == [
        (2, "date_invalid", "starts_on"),
        (2, "hours_invalid", "planned_hours"),
        (4, "no_group", "group"),
    ]


def test_direction_from_the_attendance_sheet(imports: Imports, db: Session, massage: int) -> None:
    header = ("Guruh", "Yo'nalish", "F.I.Sh.", "Sana", "Soat")
    rows = (("M-1", None, DILNOZA, DAYS[0], 4), ("M-1", "Массаж", VALI, DAYS[0], 4))
    make_citizen(db, VALI, course_id=massage)
    db.commit()
    load(imports, xlsx(header, *rows))
    group = db.scalars(select(VoucherGroup)).one()
    assert (group.raw_direction, group.course_id) == ("Массаж", massage)
    assert len(students(db)) == 2


def test_hours_that_nobody_filled_in(imports: Imports, db: Session) -> None:
    """With a plan of 0 hours the group would be finished, and everybody not admitted to the exam."""
    groups = [("Guruh", "Rejadagi soat", "O'tilgan soat"), ("M-1", 0, 0)]
    load(
        imports,
        workbook({"Guruhlar": groups, "Davomat": [("Guruh", "F.I.Sh.", DAYS[0]), ("M-1", DILNOZA, 4)]}),
    )
    group = db.scalars(select(VoucherGroup)).one()
    assert [group.planned_hours, group.held_hours] == [Decimal(120), Decimal(4)]


# --- Untidy files -----------------------------------------------------------------------------------------


def test_lines_around_the_students_are_nobody(imports: Imports, db: Session) -> None:
    """A line of totals taken for a student would raise the held hours, and with them the bar for the exam."""
    rows: Rows = [
        ("T/r", "Guruh", "F.I.Sh.", *DAYS, "Jami soat"),
        (None, None, None, "se", "ch", "pa", None),
        (None, "M-1 guruhi", None, None, None, None, None),
        (1, "M-1", DILNOZA, 4, 4, 0, 8),
        (2, "M-1", VALI, 4, 0, 4, 8),
        (None, "M-1", "Jami:", 8, 4, 4, 16),
        (None, "M-1", "Kelganlar soni", 2, 1, 1, None),
        (None, "O'quv bo'limi boshlig'i:", "Rahimov B.", None, None, None, None),
    ]
    batch = load(imports, workbook({"Davomat": rows}))
    assert (counts(batch), batch.errors) == ((2, 0, 4, 0), [])
    assert students(db) == {DILNOZA: ("M-1", True), VALI: ("M-1", True)}
    assert held(db) == {"M-1": Decimal(12)}


def test_hours_without_a_name_do_not_make_a_group(imports: Imports, db: Session) -> None:
    rows = [
        ("T/r", "Guruh", "F.I.Sh.", *DAYS),
        (1, "M-1", DILNOZA, 4, 4, 4),
        (None, "Jami soat", None, 4, 4, 4),
    ]
    batch = load(imports, workbook({"Davomat": rows}))
    assert (counts(batch), errors(batch)) == ((1, 0, 0, 1), [(3, "no_name", None)])
    assert list(held(db)) == ["M-1"]


def test_hidden_day_is_not_a_removed_day(imports: Imports, db: Session) -> None:
    """Past days are often hidden to make room on the screen, and hidden columns are never read."""

    def hide(sheet: Worksheet) -> None:
        sheet.column_dimensions["D"].hidden = True

    rows: Rows = [("T/r", "Guruh", "F.I.Sh.", *DAYS), (1, "M-1", DILNOZA, 4, 4, 4)]
    load(imports, workbook({"Davomat": rows}))
    batch = load(imports, workbook({"Davomat": [*rows[:1], (1, "M-1", DILNOZA, 4, 2, None)]}, adjust=hide))
    assert errors(batch) == [(1, "hidden_columns", None)]
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "4", "02.12": "2"}}


def test_zeros_in_days_to_come_are_no_mistake(imports: Imports, db: Session) -> None:
    batch = load(imports, wide(("M-1", DILNOZA, 4, 0, "-"), days=("22.12.2026", "23.12.2026", "24.12.2026")))
    assert (batch.errors, stored(db)) == ([], {("M-1", DILNOZA): {"22.12": "4"}})
    assert (
        load(imports, long(("M-1", DILNOZA, "22.12.2026", 4), ("M-1", DILNOZA, "23.12.2026", 0))).errors == []
    )


def test_partly_wrong_file(imports: Imports, db: Session) -> None:
    rows: Rows = [
        ("Davomat jurnali",),
        ("T/r", "Guruh", "F.I.Sh.", "01.12.2026", "02.12.2026", "Jami soat"),
        (1, "M-1", DILNOZA, 4, 4, 8),
        (2, None, VALI, 4, 4, 8),
        (3, "M-1", None, 4, 4, 8),
        (4, "M-1", "???", 4, 4, 8),
        (5, "M-1", None, None, None, 0),
        (6, "M-1", SAID, "?", "??", 0),
        ("Jami", None, None, 16, 16, 32),
        (None, None, "O'qituvchi: Rahimov B.", None, None, None),
    ]
    batch = load(imports, workbook({"Dekabr": rows, "Izoh": [("Kim", "Nima"), ("Ali", "x")]}))
    assert counts(batch) == (1, 0, 2, 4)
    assert [(error["row"], error["code"], error["column"]) for error in batch.errors] == [
        (4, "no_group", "group"),
        (5, "no_name", "name"),
        (6, "no_name", "name"),
        (8, "hours_invalid", "hours"),
        (8, "hours_invalid", "hours"),
    ]
    assert batch.summary == {
        "sheets": ["Dekabr"],
        "skipped_sheets": ["Izoh"],
        "groups": 1,
        "new_groups": 1,
        "unknown_courses": 0,
        "is_part": False,
        "students": 2,
        "new_students": 2,
        "maybe_doubled": 0,
        "not_in_list": 0,
        "days_new": 2,
        "days_updated": 0,
        "days_removed": 0,
        "left_out": 0,
        "last_day": "2026-12-02",
    }
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "4", "02.12": "4"}}


def test_file_in_which_everything_is_wrong_changes_nothing(imports: Imports, db: Session) -> None:
    load(imports, DECEMBER)
    before = stored(db)
    batch = load(imports, wide(("M-1", DILNOZA, "?", "?", "?"), (None, VALI, 4, 4, 4)))
    assert (batch.status, batch.summary["code"], batch.rows_error) == (
        ImportStatus.FAILED,
        "all_rows_failed",
        2,
    )
    assert stored(db) == before


def test_file_without_attendance(imports: Imports, db: Session) -> None:
    batch = load(imports, xlsx(("Guruh", "F.I.Sh.", "Izoh"), ("M-1", DILNOZA, "x")))
    assert (batch.status, batch.summary["code"]) == (ImportStatus.FAILED, "days_missing")
    assert db.scalars(select(VoucherGroup)).all() == []


def test_groups_with_the_name_of_the_teacher(imports: Imports, db: Session) -> None:
    header = ("Guruh", "O'qituvchi F.I.Sh.", "O'tilgan soat")
    batch = load(imports, workbook({"Guruhlar": [header, ("M-1", "Rahimov Bek", 64)]}))
    assert (counts(batch), held(db), students(db)) == ((1, 0, 0, 0), {"M-1": Decimal(64)}, {})


def test_csv(imports: Imports, db: Session) -> None:
    content = csv_file(
        ("Группа", "ФИО", *DAYS), ("M-1", DILNOZA, "4", "", "й"), delimiter=";", encoding="cp1251"
    )
    assert imports.load(content).kind == ImportKind.ATTENDANCE
    assert stored(db) == {("M-1", DILNOZA): {"01.12": "4", "03.12": "0"}}


def test_overlong_texts_do_no_harm(imports: Imports, db: Session) -> None:
    content = wide(("G" * 300, f"Aliyev {'x' * 300}", 4))
    load(imports, content)
    assert counts(load(imports, content)) == (0, 0, 1, 0)
    assert [len(code) for code in held(db)] == [120]


# --- The wizard -------------------------------------------------------------------------------------------


def test_next_month_needs_no_wizard(imports: Imports, db: Session) -> None:
    """The answers stay valid although every month has other days."""
    batch = imports.upload(wide(("M-1", DILNOZA, "+"), days=("30.11.2026",), sheet="Noyabr")).batch
    assert batch.status == ImportStatus.NEEDS_MAPPING
    imports.run(imports.agree(batch, options={"full_snapshot": True, "lesson_hours": 2}))
    december = imports.upload(wide(("M-1", DILNOZA, "+", "+"), days=DAYS[:2], sheet="Dekabr")).batch
    assert december.status == ImportStatus.RUNNING
    imports.run(december)
    assert stored(db) == {("M-1", DILNOZA): {"30.11": "2", "01.12": "2", "02.12": "2"}}


def test_answers_keep_their_type_on_the_way_from_the_browser() -> None:
    body = '{"columns": {}, "options": {"full_snapshot": true, "lesson_hours": 1}}'
    options = ImportMappingIn.model_validate_json(body).options
    assert [(name, type(value)) for name, value in options.items()] == [
        ("full_snapshot", bool),
        ("lesson_hours", int),
    ]


@pytest.mark.parametrize("answer", [{"lesson_hours": 0}, {"lesson_hours": True}, {"full_snapshot": 1}])
def test_option_of_the_wrong_type_is_refused(answer: dict[str, bool | int]) -> None:
    with pytest.raises(ApiError) as caught:
        check_options(answer, AttendanceImporter.options)
    assert (caught.value.status, caught.value.code) == (422, "mapping_option_invalid")
    assert caught.value.params == {"option": next(iter(answer))}


def test_lesson_longer_than_a_day_counts_for_nobody(imports: Imports) -> None:
    batch = load(imports, wide(("M-1", DILNOZA, "+", 4)), lesson_hours=25)
    assert errors(batch) == [(2, "hours_invalid", "01.12.2026")]


# --- Files that were read wrongly without a word ----------------------------------------------------------


def test_months_of_one_group_are_not_those_of_another(imports: Imports, db: Session) -> None:
    """A workbook with a sheet per group: each one is complete for its own months only."""
    days = ("27.11.2026", "01.12.2026")
    load(imports, wide(("M-1", DILNOZA, 4, 4), ("M-2", VALI, 4, 4), days=days))
    header = ("Guruh", "F.I.Sh.")
    sheets: dict[str, Rows] = {
        "M-1": [(*header, days[0]), ("M-1", DILNOZA, 2)],
        "M-2": [(*header, days[1]), ("M-2", VALI, 2)],
    }
    batch = load(imports, workbook(sheets))
    assert batch.summary["days_removed"] == 0
    assert stored(db) == {
        ("M-1", DILNOZA): {"27.11": "2", "01.12": "4"},
        ("M-2", VALI): {"27.11": "4", "01.12": "2"},
    }


def test_second_table_of_a_sheet_has_other_days(imports: Imports, db: Session) -> None:
    rows: Rows = [
        ("Guruh", "F.I.Sh.", "01.12.2026", "03.12.2026"),
        ("M-1", DILNOZA, 4, 4),
        (),
        ("Guruh", "F.I.Sh.", "02.12.2026", "04.12.2026"),
        ("M-2", VALI, 4, 4),
    ]
    batch = load(imports, workbook({"Dekabr": rows}))
    assert (counts(batch), batch.errors) == ((2, 0, 0, 0), [])
    assert stored(db) == {
        ("M-1", DILNOZA): {"01.12": "4", "03.12": "4"},
        ("M-2", VALI): {"02.12": "4", "04.12": "4"},
    }


def test_month_without_a_year_is_the_last_one_of_that_name(tmp_path: Path) -> None:
    """The journal of December is often uploaded in January."""
    rows = [("Guruh", "F.I.Sh.", 5, 6, 7), STUDENT]
    with open_sheets(save(tmp_path, workbook({"Dekabr": rows}))) as [opened]:
        table = read_table(opened, [spec.patterns for spec in AttendanceImporter.fields])
        assert table
        assert day_columns(table, date(2027, 1, 5))[0][1] == date(2026, 12, 5)


@pytest.mark.parametrize("above", [(1, 2, 3), ("Se", "Ch", "Pa"), ("С", "Ч", "П")])
def test_dates_below_lesson_numbers_or_weekdays(tmp_path: Path, above: Sequence[Any]) -> None:
    rows = [("T/r", "Guruh", "F.I.Sh.", *above), (None, None, None, "01.12.2026", "03.12.2026", "05.12.2026")]
    days = days_of(tmp_path, "Dekabr", *rows, (1, "M-1", DILNOZA, 4, 4, 0), (2, "M-1", VALI, 4, 0, 4))
    assert days == [date(2026, 12, 1), date(2026, 12, 3), date(2026, 12, 5)]


def test_hours_below_the_days_are_not_days(tmp_path: Path) -> None:
    rows = [("T/r", "Guruh", "F.I.Sh.", 1, 2, 3), (None, None, None, 4, 4, 6), (1, "M-1", DILNOZA, 4, 4, 0)]
    assert days_of(tmp_path, "Dekabr", *rows) == [date(2026, 12, day) for day in (1, 2, 3)]


def test_shortened_names_are_refused(imports: Imports, db: Session) -> None:
    """Dilnoza and Malika Karimova would become one student with 8 hours a day."""
    names = ("Karimova D.A.", "Karimova M A", "Sh. Umarov", "O'ktam", VALI)
    batch = load(imports, long(*(("M-1", name, DAYS[0], 4) for name in names)))
    assert errors(batch) == [(row, "name_shortened", None) for row in (2, 3, 4)]
    assert stored(db) == {("M-1", "O'ktam"): {"01.12": "4"}, ("M-1", VALI): {"01.12": "4"}}


def test_arrival_and_departure_are_no_hours(imports: Imports, db: Session) -> None:
    rows: Rows = [
        ("Guruh", "F.I.Sh.", "01.12.2026", None),
        (None, None, "Keldi", "Ketdi"),
        ("M-1", DILNOZA, time(9), time(13)),
    ]
    batch = load(imports, workbook({"Dekabr": rows}))
    assert (batch.status, stored(db)) == (ImportStatus.FAILED, {})


def test_totals_of_students_are_not_a_list_of_groups(imports: Imports, db: Session) -> None:
    header = ("Guruh", "F.I.Sh.", "Yo'nalish", "O'tilgan soat", "Qatnashgan soati")
    batch = load(imports, xlsx(header, ("M-1", DILNOZA, "Massaj", 120, 58)))
    assert (batch.status, errors(batch)) == (ImportStatus.FAILED, [(1, "days_missing", None)])


def test_weekdays_below_the_days_are_no_mistake(imports: Imports) -> None:
    rows: Rows = [
        ("Guruh", "F.I.Sh.", "20.12.2026", "21.12.2026", "23.12.2026"),
        (None, None, "Y", "D", "Ch"),
        ("M-1", DILNOZA, None, 4, None),
    ]
    assert load(imports, workbook({"Dekabr": rows})).errors == []


# --- The group stands outside the table -------------------------------------------------------------------

HEAD = ("T/r", "F.I.Sh.")
BOTH: Hours = {("M-1", DILNOZA): {"01.12": "4"}, ("M-2", VALI): {"02.12": "4"}}


@pytest.mark.parametrize(
    "sheets",
    [
        pytest.param(
            {"M-1": [(*HEAD, DAYS[0]), (1, DILNOZA, 4)], "M-2": [(*HEAD, DAYS[1]), (1, VALI, 4)]},
            id="name of the sheet",
        ),
        pytest.param(
            {"M-1 dekabr": [(*HEAD, 1), (1, DILNOZA, 4)], "M-2 (12.2026)": [(*HEAD, 2), (1, VALI, 4)]},
            id="name of the sheet with a month",
        ),
        pytest.param(
            {
                "Varaq1": [("Guruh: M-1",), (*HEAD, DAYS[0]), (1, DILNOZA, 4), (None, "O'qituvchi: Rahimov")],
                "Varaq2": [("Guruh: M-2",), (*HEAD, DAYS[1]), (1, VALI, 4)],
            },
            id="title above the table",
        ),
        pytest.param(
            {
                "Dekabr": [
                    ("M-1 guruhi",), (*HEAD, DAYS[0]), (1, DILNOZA, 4), (),
                    ("M-2 guruhi",), (*HEAD, DAYS[1]), (1, VALI, 4),
                ]
            },
            id="blocks below each other",
        ),
        pytest.param(
            {
                "Dekabr": [
                    (*HEAD, *DAYS[:2]), ("M-1 guruhi",), (1, DILNOZA, 4, None),
                    ("M-2 guruhi",), (1, VALI, None, 4),
                ]
            },
            id="lines between the students",
        ),
    ],
)  # fmt: skip
def test_group_outside_the_table(imports: Imports, db: Session, sheets: dict[str, Rows]) -> None:
    assert load(imports, workbook(sheets)).errors == []
    assert stored(db) == BOTH
    assert len(students(db)) == 2


def test_merged_group_cell_counts_for_all_its_rows(imports: Imports, db: Session) -> None:
    rows: Rows = [("Guruh", "F.I.Sh.", DAYS[0]), ("M-1", DILNOZA, 4), (None, VALI, 4), (None, SAID, 4)]
    batch = load(imports, workbook({"Dekabr": rows}, adjust=lambda sheet: sheet.merge_cells("A2:A3")))
    assert list(stored(db)) == [("M-1", DILNOZA), ("M-1", VALI)]
    assert errors(batch) == [(4, "no_group", None)]  # an empty cell that is not merged says nothing


def test_remembered_sheet_name_is_no_group_when_it_says_nothing(imports: Imports, db: Session) -> None:
    def journal(sheet: str, day: str) -> bytes:
        return workbook({sheet: [(*HEAD, day), (1, DILNOZA, 4)]})

    load(imports, journal("M-1 noyabr", "27.11.2026"))
    december = imports.upload(journal("M-1 dekabr", DAYS[0]), kind=ImportKind.ATTENDANCE).batch
    assert december.status == ImportStatus.RUNNING
    imports.run(december)
    assert stored(db) == {("M-1", DILNOZA): {"27.11": "4", "01.12": "4"}}
    unnamed = imports.upload(journal("Varaq1", DAYS[1]), kind=ImportKind.ATTENDANCE).batch
    assert unnamed.status == ImportStatus.NEEDS_MAPPING


def test_sheet_without_any_group_still_needs_one(imports: Imports) -> None:
    content = workbook({"Dekabr": [(*HEAD, *DAYS), (1, DILNOZA, 4, 4, 4)]})
    batch = imports.upload(content, kind=ImportKind.ATTENDANCE).batch
    with pytest.raises(ApiError) as caught:
        imports.agree(batch)
    assert (caught.value.code, caught.value.params) == ("mapping_field_required", {"field": "group"})
