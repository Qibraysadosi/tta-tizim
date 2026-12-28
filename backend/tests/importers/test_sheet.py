"""The "Kursga yozilganlar" sheet: cleaned rows, and what a second upload changes."""

from __future__ import annotations

from string import ascii_lowercase

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ImportBatch, SheetEnrollment
from app.models.enums import ImportStatus, NameLevel
from tests.factories import make_course
from tests.importers.conftest import Imports
from tests.importers.helpers import Rows, csv_file, workbook, xlsx

HEADER = ("F.I.Sh.", "Telefon", "Tanlagan kursi", "Izoh")
DILNOZA = ("Karimova Dilnoza Alisher qizi", "+998 00 111-11-11", "Massaj", "vaucher olgan")
VALI = ("Aliyev Vali", "00 222 22 22", "Kompyuter", None)
SAID = ("Umarov Said", "00 333 33 33", "Massaj", "ariza berishi kerak")


@pytest.fixture(autouse=True)
def courses(db: Session) -> dict[str, int]:
    """Two known courses: name -> id."""
    massage = make_course(db, "Massaj")
    computer = make_course(db, "Kompyuter savodxonligi", aliases=["kompyuter"])
    db.commit()
    return {"massaj": massage.id, "kompyuter": computer.id}


def people(db: Session, *, active: bool | None = None) -> list[SheetEnrollment]:
    db.expire_all()
    query = select(SheetEnrollment).order_by(SheetEnrollment.id)
    if active is not None:
        query = query.where(SheetEnrollment.is_active.is_(active))
    return list(db.scalars(query))


def names(rows: list[SheetEnrollment]) -> list[str]:
    return [row.raw_name for row in rows]


def counts(batch: ImportBatch) -> tuple[int, int, int, int]:
    """(new, updated, skipped, wrong) rows of a finished import."""
    assert batch.status == ImportStatus.DONE, batch.summary
    return batch.rows_new, batch.rows_updated, batch.rows_skipped, batch.rows_error


# --- Cleaning ---------------------------------------------------------------------------------------------


def test_row_is_cleaned_and_keeps_what_was_typed(
    imports: Imports, db: Session, courses: dict[str, int]
) -> None:
    row = ("КАРИМОВА  Дилноза Алишер қизи", "00 111-11-11, +998 (00) 222 22 22", "massaj va kompyuter", " x ")
    batch = imports.load(workbook({"Avgust": [("Ro'yxat",), HEADER, row]}))
    [person] = people(db)
    assert {column.name: getattr(person, column.name) for column in SheetEnrollment.__table__.columns} == {
        "id": person.id,
        "row_key": person.row_key,
        "sheet_name": "Avgust",
        "row_number": 3,
        "raw_name": "КАРИМОВА Дилноза Алишер қизи",
        "full_name": "Karimova Dilnoza Alisher qizi",
        "last_name": "Karimova",
        "first_name": "Dilnoza",
        "middle_name": "Alisher qizi",
        "name_key": "dilnuza karimuva",
        "name_level": NameLevel.FULL,
        "raw_phone": "00 111-11-11, +998 (00) 222 22 22",
        "phones": ["+998001111111", "+998002222222"],
        "raw_course": "massaj va kompyuter",
        "course_id": courses["massaj"],
        "extra_course_ids": [courses["kompyuter"]],
        "voucher_note": "x",
        "is_active": True,
        "import_batch_id": batch.id,
        "created_at": person.created_at,
        "updated_at": person.updated_at,
    }


@pytest.mark.parametrize(
    ("typed", "raw", "phones"),
    [
        (998001111111, "998001111111", ["+998001111111"]),
        (998001111111.0, "998001111111", ["+998001111111"]),
        (1111111, "1111111", []),  # Excel drops the zeros of 001111111: the number is too short now
    ],
)
def test_phone_stored_as_a_number(
    imports: Imports, db: Session, typed: float, raw: str, phones: list[str]
) -> None:
    imports.load(xlsx(HEADER, ("Aliyev Vali", typed, "Massaj", None)))
    [person] = people(db)
    assert (person.raw_phone, person.phones) == (raw, phones)


def test_partly_wrong_file(imports: Imports, db: Session) -> None:
    batch = imports.load(
        xlsx(
            HEADER,
            DILNOZA,
            (None, None, "Massaj", "kim ekani noma'lum"),
            ("Aliyev Vali", "00 222 22", "Kompyuter", None),
            ("???", "00 444 44 44", "Massaj", None),
            ("-", "yo'q", "Massaj", None),
            ("Umarov Said", None, "Astronomiya", None),
        )
    )
    assert counts(batch) == (4, 0, 0, 2)
    assert batch.errors == [
        {"row": 3, "column": None, "code": "no_name_and_phone", "params": {"sheet": "Varaq"}},
        {"row": 4, "column": "phone", "code": "phone_invalid", "params": {"sheet": "Varaq"}},
        {"row": 5, "column": "name", "code": "name_unreadable", "params": {"sheet": "Varaq"}},
        {"row": 6, "column": None, "code": "no_name_and_phone", "params": {"sheet": "Varaq"}},
    ]
    assert batch.summary == {
        "sheets": ["Varaq"],
        "skipped_sheets": [],
        "repeated_rows": 0,
        "invalid_phones": 1,
        "unknown_courses": 1,
        "is_part": False,
        "left_out": 0,
        "not_in_file": 0,
    }
    assert [(row.raw_name, row.phones, row.course_id is None) for row in people(db)] == [
        ("Karimova Dilnoza Alisher qizi", ["+998001111111"], False),
        ("Aliyev Vali", [], False),
        ("???", ["+998004444444"], False),
        ("Umarov Said", [], True),
    ]


def test_sheet_with_names_only(imports: Imports, db: Session) -> None:
    batch = imports.load(xlsx(("F.I.Sh.", "Izoh"), ("Aliyev Vali", "x"), ("Umarov Said", None)))
    assert counts(batch) == (2, 0, 0, 0)
    assert [(row.raw_phone, row.phones, row.raw_course) for row in people(db)] == [("", [], None)] * 2


def test_person_written_down_twice_is_kept_once(imports: Imports, db: Session) -> None:
    """The first row counts; a note that it lacks is taken from the repetition."""
    batch = imports.load(
        xlsx(
            HEADER, VALI, SAID, ("Vali ALIYEV", "+998002222222", "kompyuter", "keldi"), (*SAID[:3], "boshqa")
        )
    )
    assert counts(batch) == (2, 0, 2, 0)
    assert batch.summary["repeated_rows"] == 2
    assert [(row.raw_name, row.voucher_note, row.row_number) for row in people(db)] == [
        ("Aliyev Vali", "keldi", 2),
        ("Umarov Said", "ariza berishi kerak", 3),
    ]


def test_same_person_on_two_courses_is_two_rows(imports: Imports, db: Session) -> None:
    assert counts(imports.load(xlsx(HEADER, VALI, (*VALI[:2], "Massaj", None)))) == (2, 0, 0, 0)


# --- Uploading again --------------------------------------------------------------------------------------


def test_corrected_rows_are_updated_in_place(imports: Imports, db: Session) -> None:
    first = imports.load(xlsx(HEADER, DILNOZA, VALI, SAID))
    before = {row.id: row.row_key for row in people(db)}
    second = imports.load(
        xlsx(
            HEADER,
            ("Karimova Dilnoza Alisher kizi", *DILNOZA[1:]),
            (*VALI[:3], "vaucher olgan"),
            SAID,
            ("Rahimov Bek", "00 444 44 44", "Massaj", None),
        )
    )
    assert counts(second) == (1, 2, 1, 0)
    rows = people(db)
    assert {row.id: row.row_key for row in rows[:3]} == before
    assert [(row.raw_name, row.voucher_note, row.import_batch_id) for row in rows] == [
        ("Karimova Dilnoza Alisher kizi", "vaucher olgan", second.id),
        ("Aliyev Vali", "vaucher olgan", second.id),
        ("Umarov Said", "ariza berishi kerak", first.id),
        ("Rahimov Bek", None, second.id),
    ]


def test_moved_row_is_not_an_update_but_its_place_is_saved(imports: Imports, db: Session) -> None:
    first = imports.load(xlsx(HEADER, VALI, SAID))
    assert counts(imports.load(xlsx(HEADER, SAID, VALI))) == (0, 0, 2, 0)
    assert [(row.raw_name, row.row_number, row.import_batch_id) for row in people(db)] == [
        ("Aliyev Vali", 3, first.id),
        ("Umarov Said", 2, first.id),
    ]


def test_new_course_in_the_dictionary_updates_the_row(imports: Imports, db: Session) -> None:
    """The row is recognised by the typed course, so teaching the program a course does not double anybody."""
    content = xlsx(HEADER, ("Aliyev Vali", "00 222 22 22", "Astronomiya", None))
    imports.load(content)
    course = make_course(db, "Astronomiya")
    db.commit()
    assert counts(imports.load(content)) == (0, 1, 0, 0)
    assert [row.course_id for row in people(db)] == [course.id]


def test_overlong_cells_are_cut_and_do_not_look_changed(imports: Imports, db: Session) -> None:
    long_name = "Aliyev " + ascii_lowercase * 12
    content = xlsx(HEADER, (long_name, "00 222 22 22 " + "x" * 300, "Massaj", "n" * 2000))
    imports.load(content)
    [person] = people(db)
    assert (person.raw_name, len(person.raw_phone)) == (long_name[:255], 255)
    assert max(len(person.last_name or ""), len(person.first_name or "")) == 100
    assert person.voucher_note == "n" * 2000
    assert counts(imports.load(content)) == (0, 0, 1, 0)


# --- Full list or addition --------------------------------------------------------------------------------


def test_missing_people_stop_counting_and_can_return(imports: Imports, db: Session) -> None:
    imports.load(xlsx(HEADER, DILNOZA, VALI, SAID))
    second = imports.load(xlsx(HEADER, SAID))
    assert (counts(second), second.summary["left_out"]) == ((0, 0, 1, 0), 2)
    assert names(people(db, active=True)) == ["Umarov Said"]
    assert names(people(db, active=False)) == ["Karimova Dilnoza Alisher qizi", "Aliyev Vali"]

    third = imports.load(xlsx(HEADER, SAID, VALI))
    assert (counts(third), third.summary["left_out"]) == (
        (0, 1, 1, 0),
        0,
    )  # who is gone already is not counted
    assert names(people(db, active=True)) == ["Aliyev Vali", "Umarov Said"]


def test_partial_list_only_adds(imports: Imports, db: Session) -> None:
    imports.load(xlsx(HEADER, VALI))
    batch = imports.upload(xlsx(HEADER, SAID), remap=True).batch
    done = imports.run(imports.agree(batch, options={"full_snapshot": False}))
    assert (counts(done), done.summary["left_out"]) == ((1, 0, 0, 0), 0)
    assert names(people(db, active=True)) == ["Aliyev Vali", "Umarov Said"]


def test_csv_speaks_only_for_itself(imports: Imports, db: Session) -> None:
    """Google Sheets saves one sheet as CSV. The other sheets of the workbook are not in it, yet not empty."""
    imports.load(workbook({"Avgust": [HEADER, DILNOZA], "Sentabr": [HEADER, VALI, SAID]}))
    csv = imports.load(csv_file(HEADER, VALI))
    assert (counts(csv), csv.summary["left_out"]) == ((0, 0, 1, 0), 0)
    assert len(people(db, active=True)) == 3

    assert imports.load(csv_file(HEADER, SAID)).summary["left_out"] == 1  # Vali has moved into the CSV
    whole = imports.load(workbook({"Avgust": [HEADER, DILNOZA], "Sentabr": [HEADER, VALI]}))
    assert whole.summary["left_out"] == 1  # a workbook speaks for everything, the CSV included
    assert names(people(db, active=False)) == ["Umarov Said"]


def test_list_of_the_staff_is_not_a_list_of_students(imports: Imports, db: Session) -> None:
    staff = [("Ism", "Telefon", "Lavozimi"), ("Rahimov Bek", "00 444 44 44", "o'qituvchi")]
    done = imports.load(workbook({"Avgust": [HEADER, VALI], "Xodimlar": staff}))
    assert (done.summary["sheets"], done.summary["skipped_sheets"]) == (["Avgust"], ["Xodimlar"])
    assert names(people(db)) == ["Aliyev Vali"]


def test_people_of_a_sheet_that_cannot_be_read_stay(imports: Imports, db: Session) -> None:
    """Somebody deleted the header of "Sentabr" and renamed the columns of "Oktabr"; nobody left."""
    august: Rows = [HEADER, DILNOZA, VALI]
    bek = ("Rahimov Bek", "00 444 44 44", "Massaj", None)
    imports.load(workbook({"Avgust": august, "Sentabr": [HEADER, SAID], "Oktabr": [HEADER, bek]}))
    broken = {
        "Avgust": august[:2],
        "Sentabr": [SAID],
        "Oktabr": [("Kim", "Qayerda", "№"), (*bek[:1], "x", 1)],
    }
    done = imports.load(workbook(broken))
    assert done.summary["sheets"] == ["Avgust"]
    assert done.summary["skipped_sheets"] == ["Sentabr", "Oktabr"]
    assert names(people(db, active=False)) == ["Aliyev Vali"]


def test_empty_file_is_refused_without_a_question(imports: Imports, db: Session) -> None:
    """Nobody has to answer whether a list of nobody is complete, only to learn that it cannot be read."""
    rows = [(f"Karimov Sinov{letter}", f"00 444 00 {n}{n}", "Massaj") for n, letter in enumerate("abcdefghi")]
    assert counts(imports.load(xlsx(HEADER, *rows)))[0] == 9
    batch = imports.load(xlsx(HEADER))
    assert (batch.status, batch.summary["code"]) == (ImportStatus.FAILED, "no_rows")
    assert len(people(db, active=True)) == 9
