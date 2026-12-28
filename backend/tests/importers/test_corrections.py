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
from tests.factories import make_course
from tests.importers.conftest import Imports
from tests.importers.helpers import workbook, xlsx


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
