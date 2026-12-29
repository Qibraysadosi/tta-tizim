"""The same file read once more with other columns: what only the wrong reading has brought does not stay."""

from __future__ import annotations

import random
from collections.abc import Iterable, Sequence
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import AdSpend, Attendance, ImportBatch, SheetEnrollment, VoucherCitizen, VoucherGroup
from app.models.enums import ImportKind, ImportStatus
from app.services.importers import attendance, service
from app.services.metrics.ads import AdSummary, ad_summary
from app.services.metrics.filters import Filters, Gap
from tests.factories import make_course, make_lead, tashkent
from tests.importers.conftest import Imports
from tests.importers.helpers import csv_file, workbook, xlsx


def read(
    imports: Imports, kind: ImportKind, content: bytes, *, full: bool | None = None, **columns: str | None
) -> ImportBatch:
    """Through the wizard with these columns; the others are those that it suggests or remembers."""
    batch = imports.upload(content, kind=kind, remap=True).batch
    with imports.session_factory() as db:
        answer = service.preview(db, batch.id).suggested_answer()
    chosen = {name: key for name, key in {**answer.columns, **columns}.items() if key}
    options = answer.options | ({} if full is None else {"full_snapshot": full})
    done = imports.run(imports.agree(batch, columns=chosen, options=options))
    assert done.status == ImportStatus.DONE, (done.summary, done.errors)
    return done


# --- «Kursga yozilganlar» ---------------------------------------------------------------------------------

SHEET = ("F.I.Sh.", "Telefon", "Qo'shimcha raqam", "Tanlagan kursi", "Izoh")
DILNOZA = ("Karimova Dilnoza", "00 111 11 11", "00 111 00 01", "Massaj", None)
VALI = ("Aliyev Vali", "00 222 22 22", "00 222 00 02", "Massaj", "keldi")
SAID = ("Umarov Said", "00 333 33 33", "00 333 00 03", "Massaj", None)
WRONG, RIGHT = {"phone": "qoshimcha raqam"}, {"phone": "telefon"}


def enrolled(db: Session) -> list[tuple[str, str]]:
    """Everybody who counts: name and phone."""
    db.expire_all()
    rows = db.scalars(select(SheetEnrollment).where(SheetEnrollment.is_active).order_by(SheetEnrollment.id))
    return [(row.raw_name, row.raw_phone) for row in rows]


@pytest.mark.parametrize("full", [False, True], ids=["a part", "the whole list"])
def test_wrong_phone_column(imports: Imports, db: Session, full: bool) -> None:
    """Without a question: the people who are missing from the file are its own mistakes."""
    people = [
        (f"Karimov Sinov{chr(97 + n)}", f"00 444 00 {n}{n}", f"00 555 00 {n}{n}", "Massaj", "")
        for n in range(9)
    ]
    file = xlsx(SHEET, *people)
    read(imports, ImportKind.SHEET, file, full=full, **WRONG)
    done = read(imports, ImportKind.SHEET, file, full=full, **RIGHT)
    assert enrolled(db) == [(name, phone) for name, phone, *_ in people]
    assert (done.rows_new, done.summary["taken_back"], done.summary["left_out"]) == (9, 9, 0)


def test_rows_that_another_file_has_had_stay(imports: Imports, db: Session) -> None:
    """Vali was there before the wrong reading, which has only changed the note. Said came again after it."""
    file = xlsx(SHEET, DILNOZA, VALI, SAID)
    second_numbers = [(name, second, None, course, note) for name, _, second, course, note in (VALI, SAID)]
    before, after = ((*second_numbers[0][:4], "eski izoh"),), (second_numbers[1],)
    read(imports, ImportKind.SHEET, xlsx(SHEET, *before), full=False, **RIGHT)
    read(imports, ImportKind.SHEET, file, full=False, **WRONG)
    read(imports, ImportKind.SHEET, xlsx(SHEET, *after), full=False, **RIGHT)
    done = read(imports, ImportKind.SHEET, file, full=False, **RIGHT)
    assert done.summary["taken_back"] == 1
    assert enrolled(db) == [
        (VALI[0], VALI[2]),
        (SAID[0], SAID[2]),
        *(row[:2] for row in (DILNOZA, VALI, SAID)),
    ]


def test_right_at_the_third_attempt(imports: Imports, db: Session) -> None:
    file = xlsx(SHEET, DILNOZA, VALI)
    read(imports, ImportKind.SHEET, file, full=False, **WRONG)
    read(imports, ImportKind.SHEET, file, full=False, phone="telefon", course="izoh", note=None)
    done = read(imports, ImportKind.SHEET, file, full=False, phone="telefon", course="tanlagan kursi")
    assert enrolled(db) == [DILNOZA[:2], VALI[:2]]
    assert done.summary["taken_back"] == 2  # the first two are gone since the second attempt


@pytest.mark.parametrize("order", [(0, 1), (1, 0)], ids=["first file first", "second file first"])
def test_wrong_answer_that_has_read_two_files(imports: Imports, db: Session, order: tuple[int, int]) -> None:
    """The answer is remembered, so the next file is read with it, too. The two wrong readings do not vouch
    for each other once both files are corrected."""
    files = xlsx(SHEET, DILNOZA, VALI), xlsx(SHEET, DILNOZA, VALI, SAID)
    read(imports, ImportKind.SHEET, files[0], full=False, **WRONG)
    second = imports.run(imports.upload(files[1]).batch)
    assert (second.status, second.rows_new, second.rows_skipped) == (ImportStatus.DONE, 1, 2)
    for number in order:
        read(imports, ImportKind.SHEET, files[number], full=False, **RIGHT)
    assert sorted(enrolled(db)) == sorted(row[:2] for row in (DILNOZA, VALI, SAID))


def test_corrected_mistakes_of_another_file_do_not_come_back(imports: Imports, db: Session) -> None:
    file, other = xlsx(SHEET, DILNOZA, VALI), xlsx(SHEET, SAID)
    read(imports, ImportKind.SHEET, file, full=False, **WRONG)
    read(imports, ImportKind.SHEET, other, full=True, **RIGHT)  # lets the wrong rows go
    read(imports, ImportKind.SHEET, file, full=False, **RIGHT)
    done = read(imports, ImportKind.SHEET, other, full=False)
    assert "brought_back" not in done.summary
    assert sorted(enrolled(db)) == sorted(row[:2] for row in (DILNOZA, VALI, SAID))


def test_part_that_was_taken_for_the_whole_list(imports: Imports, db: Session) -> None:
    """Nobody has to look for the last complete list to get the others back."""
    everybody, part = xlsx(SHEET, DILNOZA, VALI, SAID), xlsx(SHEET, VALI)
    read(imports, ImportKind.SHEET, everybody, full=True, **RIGHT)
    done = read(imports, ImportKind.SHEET, part, full=True)
    assert (done.summary["is_part"], done.summary["left_out"], enrolled(db)) == (False, 2, [VALI[:2]])
    done = read(imports, ImportKind.SHEET, part, full=False)
    assert (done.summary["is_part"], done.summary["brought_back"], done.summary["not_in_file"]) == (
        True,
        2,
        2,
    )
    assert enrolled(db) == [DILNOZA[:2], VALI[:2], SAID[:2]]


def test_people_whom_another_complete_list_does_not_have_stay_away(imports: Imports, db: Session) -> None:
    everybody, part = xlsx(SHEET, DILNOZA, VALI, SAID), xlsx(SHEET, VALI)
    read(imports, ImportKind.SHEET, everybody, full=True, **RIGHT)
    read(imports, ImportKind.SHEET, part, full=True)
    read(imports, ImportKind.SHEET, xlsx(SHEET, DILNOZA, VALI), full=True)
    done = read(imports, ImportKind.SHEET, part, full=False)
    assert "brought_back" not in done.summary
    assert enrolled(db) == [DILNOZA[:2], VALI[:2]]


def test_list_of_another_place_has_no_say_about_them(imports: Imports, db: Session) -> None:
    """A CSV file is complete for itself, but it says nothing about the people of a workbook."""
    everybody, part = xlsx(SHEET, DILNOZA, VALI, SAID), xlsx(SHEET, VALI)
    read(imports, ImportKind.SHEET, everybody, full=True, **RIGHT)
    read(imports, ImportKind.SHEET, part, full=True)
    other = ("Rahimov Bek", "00 444 44 44", None, "Massaj", None)
    read(imports, ImportKind.SHEET, csv_file(SHEET, other), full=True)
    done = read(imports, ImportKind.SHEET, part, full=False)
    assert done.summary["brought_back"] == 2
    assert sorted(enrolled(db)) == sorted(row[:2] for row in (DILNOZA, VALI, SAID, other))


def test_people_of_a_sheet_that_is_not_read_this_time_stay(imports: Imports, db: Session) -> None:
    """Without a course column the sheet is no list. Its people are out of sight, not gone."""
    august = [("F.I.Sh.", "Telefon", "Soha"), ("Rahimov Bek", "00 444 44 44", "Massaj")]
    file = workbook({"Avgust": august, "Sentabr": [SHEET, VALI]})
    read(imports, ImportKind.SHEET, file, full=False, course="soha", phone="telefon")
    done = read(imports, ImportKind.SHEET, file, full=False, course="tanlagan kursi", phone="telefon")
    assert done.summary["skipped_sheets"] == ["Avgust"]
    assert enrolled(db) == [("Rahimov Bek", "00 444 44 44"), VALI[:2]]


# --- The voucher list -------------------------------------------------------------------------------------

LIST = ("Ariza raqami", "Shartnoma", "F.I.Sh.", "Tuman", "Yo'nalish", "Izoh", "Guruh")
CITIZENS = [
    (
        "A-15",
        "X-1",
        "Karimova Dilnoza Alisher qizi",
        "Yashnobod tumani",
        "Massaj",
        "Telefon qildik",
        "MAS-01",
    ),
    ("A-90", "X-2", "Aliyev Vali", "Qibray tumani", "Massaj", "Keyin keladi", "MAS-01"),
    ("B-07", "X-3", "Umarov Said", "Yashnobod tumani", "SMM", "Hujjati to'liq", "SMM-01"),
]


@pytest.fixture
def courses(db: Session) -> None:
    make_course(db, "Massaj")
    make_course(db, "SMM")
    db.commit()


def citizens(db: Session) -> dict[int, tuple[str, str | None, str | None]]:
    """Everybody who counts: name, number of the application, group."""
    db.expire_all()
    rows = db.scalars(select(VoucherCitizen).where(VoucherCitizen.is_active).order_by(VoucherCitizen.id))
    return {row.id: (row.raw_name, row.application_no, row.group.code if row.group else None) for row in rows}


def groups(db: Session) -> list[str]:
    db.expire_all()
    return list(db.scalars(select(VoucherGroup.code).order_by(VoucherGroup.code)))


def of_the_list(people: Iterable[Sequence[Any]] = CITIZENS) -> list[tuple[str, str, str]]:
    return [(name, number, group) for number, _, name, _, _, _, group in people]


@pytest.mark.usefixtures("courses")
@pytest.mark.parametrize("known_before", [False, True], ids=["new people", "known from another file"])
def test_wrong_number_of_the_application(imports: Imports, db: Session, known_before: bool) -> None:
    """The numbers are the keys of the rows. Nobody is doubled, and the lessons stay with their people."""
    file = xlsx(LIST, *CITIZENS)
    if known_before:
        read(imports, ImportKind.VOUCHER, xlsx(LIST[2:], *(row[2:] for row in CITIZENS)), full=False)
    read(imports, ImportKind.VOUCHER, file, full=False, application_no="shartnoma")
    before = citizens(db)
    dilnoza, *_ = before
    group = db.scalar(select(VoucherGroup.id).where(VoucherGroup.code == "MAS-01"))
    db.add(Attendance(citizen_id=dilnoza, group_id=group, day=date(2026, 11, 2), hours=4))
    db.commit()

    done = read(imports, ImportKind.VOUCHER, file, full=False, application_no="ariza raqami")
    assert citizens(db) == dict(zip(before, of_the_list(), strict=True))
    assert (done.rows_new, done.rows_updated, done.summary["joined"]) == (0, 3, 3)
    assert db.scalars(select(Attendance.citizen_id)).all() == [dilnoza]


@pytest.mark.usefixtures("courses")
def test_wrong_name_and_group(imports: Imports, db: Session) -> None:
    """Groups named after districts disappear together with the people called "Telefon qildik"."""
    other = xlsx(LIST, ("C-01", "X-9", "Rahimov Bek", "Chilonzor", "SMM", None, "Qibray tumani"))
    file = xlsx(LIST, *CITIZENS)
    read(imports, ImportKind.VOUCHER, other, full=False)
    read(
        imports,
        ImportKind.VOUCHER,
        file,
        full=False,
        name="izoh",
        application_no=None,
        group="tuman",
        district=None,
    )
    assert groups(db) == ["Qibray tumani", "Yashnobod tumani"]

    right = {"name": "f i sh", "application_no": "ariza raqami", "group": "guruh", "district": "tuman"}
    done = read(imports, ImportKind.VOUCHER, file, full=False, **right)
    assert list(citizens(db).values()) == [("Rahimov Bek", "C-01", "Qibray tumani"), *of_the_list()]
    assert groups(db) == ["MAS-01", "Qibray tumani", "SMM-01"]  # the other file does have such a group
    assert (done.rows_new, done.summary["taken_back"], done.summary["not_in_file"]) == (3, 3, 1)


DATED = ("F.I.Sh.", "Yo'nalish", "Qo'shilgan sana", "Vaucher sanasi")
STUDENTS = [
    ("Karimova Dilnoza Alisher qizi", "Massaj", "01.10.2026", "05.10.2026"),
    ("Aliyev Vali Anvar o'g'li", "Massaj", "02.10.2026", "06.10.2026"),
]


def lessons_of(db: Session) -> dict[str, tuple[bool, str | None, Decimal]]:
    """Name -> does the citizen count, the day of the application, all hours."""
    db.expire_all()
    found: dict[str, tuple[bool, str | None, Decimal]] = {}
    for row in db.scalars(select(VoucherCitizen).order_by(VoucherCitizen.is_active)):
        hours = db.scalars(select(Attendance.hours).where(Attendance.citizen_id == row.id)).all()
        found[row.raw_name] = (row.is_active, str(row.added_on), sum(hours, Decimal(0)))
    return found


def journal_of(students: Iterable[Sequence[Any]]) -> bytes:
    rows = [
        (n, "MAS-01", name, "Rahimov Bek", f"0{day}.12.2026", 4, 7)
        for day in (1, 2, 3, 4)
        for n, (name, *_) in enumerate(students, start=1)
    ]
    return xlsx(JOURNAL, *rows)


@pytest.mark.usefixtures("_today", "courses")
def test_list_that_is_corrected_after_the_journal(imports: Imports, db: Session) -> None:
    """A list without numbers and groups, as TZ 2.4 describes it. The journal in between has put its people
    into a group. That does not make them strangers to the file, and the hours stay with them."""
    file = xlsx(DATED, *STUDENTS)
    swapped = {"added_on": "vaucher sanasi", "voucher_on": "qoshilgan sana"}
    read(imports, ImportKind.VOUCHER, file, full=True, **swapped)
    read(imports, ImportKind.ATTENDANCE, journal_of(STUDENTS), full=True, **LESSON_COLUMNS)
    right = {"added_on": "qoshilgan sana", "voucher_on": "vaucher sanasi"}
    done = read(imports, ImportKind.VOUCHER, file, full=True, **right)
    assert lessons_of(db) == {
        STUDENTS[0][0]: (True, "2026-10-01", Decimal(16)),
        STUDENTS[1][0]: (True, "2026-10-02", Decimal(16)),
    }
    assert (done.rows_new, done.summary["joined"], done.summary["left_out_with_hours"]) == (0, 2, 0)


@pytest.mark.usefixtures("_today", "courses")
def test_hours_follow_a_corrected_day_when_the_journal_is_read_again(imports: Imports, db: Session) -> None:
    """The next list has another day for one student. The result advises to upload the journal again."""
    read(imports, ImportKind.VOUCHER, xlsx(DATED, *STUDENTS), full=True)
    journal = journal_of(STUDENTS)
    read(imports, ImportKind.ATTENDANCE, journal, full=True, **LESSON_COLUMNS)
    corrected = [(*STUDENTS[0][:2], "03.10.2026", STUDENTS[0][3]), STUDENTS[1]]
    done = read(imports, ImportKind.VOUCHER, xlsx(DATED, *corrected), full=True)
    assert done.summary["left_out_with_hours"] == 1
    batch = imports.upload(journal, force=True).batch
    done = imports.run(batch)
    assert (done.status, done.summary["days_removed"]) == (ImportStatus.DONE, 0)  # and no question about it
    assert lessons_of(db)[STUDENTS[0][0]] == (True, "2026-10-03", Decimal(16))


@pytest.mark.usefixtures("courses")
def test_wrong_name_beside_a_list_without_numbers(imports: Imports, db: Session) -> None:
    """The number was right, so the corrected row keeps its key. Its person is known from another file."""
    read(imports, ImportKind.VOUCHER, xlsx(LIST[2:], *(row[2:] for row in CITIZENS)), full=False)
    before = citizens(db)
    file = xlsx(LIST, *CITIZENS)
    read(imports, ImportKind.VOUCHER, file, full=False, name="izoh", application_no="ariza raqami")
    read(imports, ImportKind.VOUCHER, file, full=False, name="f i sh")
    assert citizens(db) == dict(zip(before, of_the_list(), strict=True))


@pytest.mark.usefixtures("courses")
def test_list_without_numbers_that_came_while_the_names_were_wrong(imports: Imports, db: Session) -> None:
    """Both rows of a person are confirmed by then, one of each list."""
    file = xlsx(LIST, *CITIZENS)
    read(imports, ImportKind.VOUCHER, xlsx(LIST, CITIZENS[0]), full=False, application_no="ariza raqami")
    read(imports, ImportKind.VOUCHER, file, full=False, name="izoh")
    read(
        imports, ImportKind.VOUCHER, xlsx(LIST[2:], *(row[2:] for row in CITIZENS)), full=False, name="f i sh"
    )
    read(imports, ImportKind.VOUCHER, file, full=False, name="f i sh", application_no="ariza raqami")
    assert sorted(citizens(db).values()) == sorted(of_the_list())


NUMBERED = [("A-15", *STUDENTS[0]), ("A-90", *STUDENTS[1])]


@pytest.mark.usefixtures("courses")
def test_wrong_day_beside_a_list_with_numbers(imports: Imports, db: Session) -> None:
    """The corrected people are those of the other list, not the ones that the wrong day has made."""
    read(imports, ImportKind.VOUCHER, xlsx(("Ariza raqami", *DATED), *NUMBERED), full=False)
    file = xlsx((*DATED, "Guruh"), *((*row, "MAS-01") for row in STUDENTS))
    swapped = {"added_on": "vaucher sanasi", "voucher_on": "qoshilgan sana"}
    read(imports, ImportKind.VOUCHER, file, full=False, **swapped)
    right = {"added_on": "qoshilgan sana", "voucher_on": "vaucher sanasi"}
    read(imports, ImportKind.VOUCHER, file, full=False, **right)
    assert list(citizens(db).values()) == [(name, number, "MAS-01") for number, name, *_ in NUMBERED]


@pytest.mark.usefixtures("courses")
def test_number_proves_who_it_is(imports: Imports, db: Session) -> None:
    """A list without numbers has been there since, and the day of the application is another one now."""
    header = ("Ariza raqami", *DATED)
    read(imports, ImportKind.VOUCHER, xlsx(header, *NUMBERED), full=False)
    read(imports, ImportKind.VOUCHER, xlsx(DATED, *STUDENTS), full=False)
    corrected = (*NUMBERED[0][:3], "03.10.2026", NUMBERED[0][4])
    done = read(imports, ImportKind.VOUCHER, xlsx(header, corrected, NUMBERED[1]), full=False)
    assert (done.rows_new, len(citizens(db))) == (0, 2)
    assert lessons_of(db)[STUDENTS[0][0]][:2] == (True, "2026-10-03")


@pytest.mark.usefixtures("courses")
def test_column_that_was_chosen_by_mistake_and_does_not_exist(imports: Imports, db: Session) -> None:
    """A file does not erase what it has no column for, except what it has brought itself."""
    file = xlsx(LIST, *CITIZENS)
    read(imports, ImportKind.VOUCHER, xlsx(LIST, CITIZENS[2]), full=False)
    read(imports, ImportKind.VOUCHER, file, full=False, district="izoh")
    done = read(imports, ImportKind.VOUCHER, file, full=False, district=None)
    assert [row.raw_district for row in db.scalars(select(VoucherCitizen).order_by(VoucherCitizen.id))] == [
        "Hujjati to'liq",  # known from another file as well: what stood there before is not known any more
        None,
        None,
    ]
    assert (done.rows_updated, done.rows_skipped) == (2, 1)


@pytest.mark.usefixtures("courses")
def test_hours_of_people_who_are_taken_back_are_reported(imports: Imports, db: Session) -> None:
    file = xlsx(LIST, *CITIZENS)
    read(imports, ImportKind.VOUCHER, file, full=False, name="izoh")
    wrong, *_ = citizens(db)
    group = db.scalar(select(VoucherGroup.id).where(VoucherGroup.code == "MAS-01"))
    db.add(Attendance(citizen_id=wrong, group_id=group, day=date(2026, 11, 2), hours=4))
    db.commit()
    done = read(imports, ImportKind.VOUCHER, file, full=False, name="f i sh", application_no=None)
    assert (done.summary["taken_back"], done.summary["left_out_with_hours"]) == (3, 1)


# --- Attendance -------------------------------------------------------------------------------------------

JOURNAL = ("T/r", "Guruh", "F.I.Sh.", "Ustoz", "Sana", "Soat", "Xona")
LESSONS = [
    (1, "MAS-01", "Karimova Dilnoza Alisher qizi", "Rahimov Bek", "01.12.2026", 4, 7),
    (2, "MAS-01", "Aliyev Vali Anvar o'g'li", "Rahimov Bek", "01.12.2026", 2, 7),
    (3, "MAS-01", "Karimova Dilnoza Alisher qizi", "Rahimov Bek", "02.12.2026", 4, 7),
    (4, "SMM-01", "Umarov Said Botir o'g'li", "Tosheva Nodira", "01.12.2026", 3, 9),
]
LESSON_COLUMNS = {"group": "guruh", "name": "f i sh", "day": "sana", "hours": "soat"}


@pytest.fixture
def _today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(attendance, "local_today", lambda: date(2026, 12, 22))


def hours(db: Session) -> dict[tuple[str, str], dict[int, Decimal]]:
    """(group, student) -> day -> hours."""
    db.expire_all()
    found: dict[tuple[str, str], dict[int, Decimal]] = {}
    query = select(Attendance).join(Attendance.group).join(Attendance.citizen)
    for row in db.scalars(query.order_by(VoucherGroup.code, VoucherCitizen.full_name, Attendance.day)):
        found.setdefault((row.group.code, row.citizen.full_name), {})[row.day.day] = row.hours
    return found


def of_the_journal() -> dict[tuple[str, str], dict[int, Decimal]]:
    found: dict[tuple[str, str], dict[int, Decimal]] = {}
    for _, group, name, _, day, count, _ in sorted(LESSONS, key=lambda row: (row[1], row[2], row[4])):
        found.setdefault((group, name), {})[int(day[:2])] = Decimal(count)
    return found


@pytest.mark.usefixtures("_today")
@pytest.mark.parametrize("full", [False, True], ids=["a part", "all lessons"])
@pytest.mark.parametrize(
    "wrong",
    [
        pytest.param({"group": "t r"}, id="group"),
        pytest.param({"name": "ustoz"}, id="name"),
        pytest.param({"hours": "xona"}, id="hours"),
        pytest.param({"group": "xona", "name": "ustoz"}, id="group and name"),
    ],
)
def test_wrong_column_of_the_journal(
    imports: Imports, db: Session, wrong: dict[str, str], full: bool
) -> None:
    file = xlsx(JOURNAL, *LESSONS)
    read(imports, ImportKind.ATTENDANCE, file, full=full, **LESSON_COLUMNS | wrong)
    done = read(imports, ImportKind.ATTENDANCE, file, full=full, **LESSON_COLUMNS)
    assert hours(db) == of_the_journal()
    assert groups(db) == ["MAS-01", "SMM-01"]
    assert {name: group for name, _, group in citizens(db).values()} == {
        name: group for group, name in of_the_journal()
    }
    assert done.rows_error == 0
    held = select(VoucherGroup.code, VoucherGroup.held_hours).order_by(VoucherGroup.code)
    assert db.execute(held).tuples().all() == [("MAS-01", Decimal(8)), ("SMM-01", Decimal(3))]


@pytest.mark.usefixtures("_today")
@pytest.mark.parametrize("full", [False, True], ids=["a part", "all lessons"])
@pytest.mark.parametrize("order", [(0, 1), (1, 0)], ids=["first file first", "second file first"])
def test_wrong_answer_that_has_read_two_journals(
    imports: Imports, db: Session, order: tuple[int, int], full: bool
) -> None:
    """Two exports of one month. No later import speaks about the wrong groups, so nothing else would ever
    delete their hours."""
    files = xlsx(JOURNAL, *LESSONS[:2]), xlsx(JOURNAL, *LESSONS)
    wrong = LESSON_COLUMNS | {"group": "xona", "name": "ustoz"}
    read(imports, ImportKind.ATTENDANCE, files[0], full=full, **wrong)
    assert imports.run(imports.upload(files[1]).batch).status == ImportStatus.DONE
    for number in (*order, 1):
        read(imports, ImportKind.ATTENDANCE, files[number], full=full, **LESSON_COLUMNS)
    assert hours(db) == of_the_journal()
    assert groups(db) == ["MAS-01", "SMM-01"]
    assert sorted(name for name, *_ in citizens(db).values()) == sorted(
        {name for _, name in of_the_journal()}
    )


@pytest.mark.usefixtures("_today")
def test_lessons_that_another_file_has_had_stay(imports: Imports, db: Session) -> None:
    """The teacher of the first group attends the second one: only the days that no other file has go."""
    file = xlsx(JOURNAL, *LESSONS)
    as_student = (9, "MAS-01", "Rahimov Bek", "Tosheva Nodira", "01.12.2026", 4, 7)
    read(imports, ImportKind.ATTENDANCE, file, full=False, **LESSON_COLUMNS | {"name": "ustoz"})
    assert hours(db)["MAS-01", "Rahimov Bek"].keys() == {1, 2}
    read(imports, ImportKind.ATTENDANCE, xlsx(JOURNAL, as_student), full=False, **LESSON_COLUMNS)
    read(imports, ImportKind.ATTENDANCE, file, full=False, **LESSON_COLUMNS)
    assert hours(db) == of_the_journal() | {("MAS-01", "Rahimov Bek"): {1: Decimal(4)}}


@pytest.mark.usefixtures("_today", "courses")
def test_citizen_who_was_put_into_a_wrong_group(imports: Imports, db: Session) -> None:
    """The voucher list knows the student, but not the group. A wrong column proves nothing against it."""
    citizen = ("A-15", "X-1", "Karimova Dilnoza", "Yashnobod tumani", "Massaj", None, None)
    read(imports, ImportKind.VOUCHER, xlsx(LIST, citizen), full=False)
    header = ("Kasb", "Guruh", "F.I.Sh.", "Sana", "Soat")
    file = xlsx(header, ("Massaj", "MAS-01", "Karimova Dilnoza", "01.12.2026", 4))
    columns = {"name": "f i sh", "day": "sana", "hours": "soat"}
    read(imports, ImportKind.ATTENDANCE, file, full=False, group="kasb", direction=None, **columns)
    read(imports, ImportKind.ATTENDANCE, file, full=False, group="guruh", direction="kasb", **columns)
    assert list(citizens(db).values()) == [("Karimova Dilnoza", "A-15", "MAS-01")]
    assert groups(db) == ["MAS-01"]


# --- Advertising ------------------------------------------------------------------------------------------

REPORT = ("Campaign name", "Ad set name", "Day", "Amount spent (USD)")
ADVERTS = [
    ("Lid - Massaj", "Toshkent 22-45", "2026-12-01", 12.4),
    ("Lid - Massaj", "Toshkent 22-45", "2026-12-02", 10),
    ("Lid - SMM", "Yoshlar", "2026-12-01", 5.1),
]


def test_money_under_the_name_of_a_wrong_column_is_not_counted_twice(imports: Imports, db: Session) -> None:
    file = xlsx(REPORT, *ADVERTS)
    read(imports, ImportKind.ADS, xlsx(REPORT, ("Yoshlar", None, "2026-12-01", 5.1)))
    read(imports, ImportKind.ADS, file, campaign="ad set name", ad_set=None)
    done = read(imports, ImportKind.ADS, file, campaign="campaign name", ad_set="ad set name")
    rows = db.scalars(select(AdSpend).order_by(AdSpend.id))
    assert (
        [(row.campaign, row.ad_set, row.day.day, float(row.spend)) for row in rows]
        == [
            ("Yoshlar", None, 1, 5.1),  # another report has it, too
            *((campaign, ad_set, int(day[-2:]), spend) for campaign, ad_set, day, spend in ADVERTS),
        ]
    )
    assert done.summary["taken_back"] == 2


def test_wrong_answer_that_has_read_two_reports(imports: Imports, db: Session) -> None:
    """Every report begins two weeks before the end of the last one. The money of the common days would stay
    doubled for ever: no report is a complete list that could let the wrong rows go."""
    first, second = xlsx(REPORT, *ADVERTS), xlsx(REPORT, *ADVERTS, ("Lid - SMM", "Yoshlar", "2026-12-03", 7))
    read(imports, ImportKind.ADS, first, campaign="ad set name", ad_set=None)
    assert imports.run(imports.upload(second).batch).status == ImportStatus.DONE
    for file in (first, second):
        read(imports, ImportKind.ADS, file, campaign="campaign name", ad_set="ad set name")
    rows = db.execute(select(AdSpend.campaign, AdSpend.day, AdSpend.spend).order_by(AdSpend.id)).all()
    assert sorted((campaign, day.day, float(spend)) for campaign, day, spend in rows) == [
        ("Lid - Massaj", 1, 12.4),
        ("Lid - Massaj", 2, 10.0),
        ("Lid - SMM", 1, 5.1),
        ("Lid - SMM", 3, 7.0),
    ]


def test_days_of_a_wrong_column_do_not_hide_a_missing_report(imports: Imports, db: Session) -> None:
    """The first report was read by the day on which somebody had written its rows, the 10th to the 14th."""
    header = ("Campaign name", "Sana", "Yozilgan sana", "Amount spent (USD)")
    first = xlsx(header, *(("Lid", f"2026-12-{day:02}", f"2026-12-{day + 9}", 2) for day in range(1, 6)))
    later = xlsx(header, *(("Lid", f"2026-12-{day}", None, 2) for day in range(15, 21)))
    for day in range(1, 21):
        make_lead(db, received_at=tashkent(f"2026-12-{day:02}"))
    db.commit()
    read(imports, ImportKind.ADS, first, day="yozilgan sana")
    for file in (later, first):
        read(imports, ImportKind.ADS, file, day="sana")
    summary = ad_summary(db, Filters(date(2026, 12, 1), date(2026, 12, 20)))
    assert summary.gaps == (Gap(date(2026, 12, 6), date(2026, 12, 14)),)
    assert [cost.per_lead for cost in summary.costs] == [2]  # 22 / 11, not 22 / 16


def test_one_report_over_a_pause_makes_its_days_known(imports: Imports, db: Session) -> None:
    """Adverts were paused from the 10th to the 14th, and the weekly reports have no rows for these days."""
    for day in range(1, 22):
        make_lead(db, received_at=tashkent(f"2026-12-{day:02}"))
    db.commit()

    def after(*days: int) -> AdSummary:
        """One more report, with 2.00 on each of these days."""
        rows = (("Lid", f"2026-12-{day:02}", 2) for day in days)
        read(imports, ImportKind.ADS, xlsx(("Campaign name", "Day", "Amount spent (USD)"), *rows))
        return ad_summary(db, Filters(date(2026, 12, 1), date(2026, 12, 21)))

    after(*range(1, 8))
    after(8, 9)
    weekly = after(*range(15, 22))
    assert weekly.gaps == (Gap(date(2026, 12, 10), date(2026, 12, 14)),)
    assert weekly.costs[0].per_lead == 2  # 32 / 16
    whole = after(*range(1, 10), *range(15, 22))  # as the page advises
    assert whole.gaps == ()
    assert whole.costs[0].per_lead == Decimal(32) / 21


# --- Any wrong column -------------------------------------------------------------------------------------


def everything(db: Session) -> dict[str, list[tuple[Any, ...]]]:
    """All that counts in the panel, without ids: people, citizens, groups, lessons, money."""
    db.expire_all()
    sheet = select(SheetEnrollment).where(SheetEnrollment.is_active)
    citizen = select(VoucherCitizen).where(VoucherCitizen.is_active)
    return {
        "sheet": sorted(
            (r.raw_name, r.raw_phone, r.raw_course or "", r.voucher_note or "") for r in db.scalars(sheet)
        ),
        "citizens": sorted(
            (
                r.raw_name,
                r.origin,
                r.application_no or "",
                r.raw_district or "",
                r.raw_direction or "",
                r.group.code if r.group else "",
            )
            for r in db.scalars(citizen)
        ),
        "groups": sorted(
            (r.code, r.held_hours, r.raw_direction or "") for r in db.scalars(select(VoucherGroup))
        ),
        "lessons": sorted(
            (r.group.code, r.citizen.raw_name, r.day, r.hours)
            for r in db.scalars(select(Attendance).join(Attendance.citizen))
        ),
        "money": sorted((r.day, r.campaign, r.ad_set or "", r.spend) for r in db.scalars(select(AdSpend))),
    }


KINDS: dict[ImportKind, tuple[bytes, dict[str, str], tuple[str, ...]]] = {
    ImportKind.SHEET: (
        xlsx(SHEET, DILNOZA, VALI, SAID, ("Aliyev Vali", "00 222 22 22", "00 555 55 55", "SMM", "x")),
        {"name": "f i sh", "phone": "telefon", "course": "tanlagan kursi", "note": "izoh"},
        ("qoshimcha raqam",),
    ),
    ImportKind.VOUCHER: (
        xlsx(LIST, *CITIZENS, ("B-08", "X-4", "Umarov Said", "Qibray tumani", "Massaj", "Kasal", "MAS-02")),
        {
            "name": "f i sh",
            "application_no": "ariza raqami",
            "district": "tuman",
            "direction": "yonalish",
            "group": "guruh",
        },
        ("shartnoma", "izoh"),
    ),
    ImportKind.ATTENDANCE: (
        xlsx(JOURNAL, *LESSONS, (5, "MAS-01", "Umarova Lola", "Rahimov Bek", "02.12.2026", None, 7)),
        LESSON_COLUMNS,
        ("t r", "ustoz", "xona"),
    ),
    ImportKind.ADS: (
        xlsx(REPORT, *ADVERTS),
        {"day": "day", "campaign": "campaign name", "ad_set": "ad set name", "spend": "amount spent usd"},
        (),
    ),
}


@pytest.mark.usefixtures("_today", "courses")
@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("kind", list(KINDS))
def test_after_the_correction_nothing_reminds_of_the_mistake(
    imports: Imports, db: Session, kind: ImportKind, seed: int
) -> None:
    """The columns are shuffled and some are left out, then the right answer is given. The panel must look as
    if it had been given at once."""
    file, right, others = KINDS[kind]
    chance = random.Random(f"{kind} {seed}")
    keys = [*right.values(), *others]
    full = chance.random() < 0.5
    for _attempt in range(chance.choice((1, 1, 2))):
        chance.shuffle(keys)
        wrong = dict(zip(right, keys, strict=False))
        required = {"sheet": {"name"}, "voucher": {"name"}, "attendance": {"group"}, "ads": {*right}}[kind]
        columns = {
            name: key if name in required or chance.random() < 0.8 else None for name, key in wrong.items()
        }
        batch = imports.upload(file, kind=kind, remap=True).batch
        with imports.session_factory() as session:
            options = service.preview(session, batch.id).options
        options |= {"full_snapshot": full} if "full_snapshot" in options else {}
        chosen = {name: key for name, key in columns.items() if key}
        imports.run(imports.agree(batch, columns=chosen, values={}, options=options))  # may also fail
    read(imports, kind, file, full=None if kind == ImportKind.ADS else full, **right)
    after_all = everything(db)

    for table in (Attendance, VoucherCitizen, VoucherGroup, SheetEnrollment, AdSpend):
        db.execute(delete(table))
    db.commit()
    read(imports, kind, file, full=None if kind == ImportKind.ADS else full, **right)
    assert after_all == everything(db)
