"""The column wizard: guessing columns, checking the answer, remembering it for the next file."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.models import ImportMapping
from app.models.enums import ImportKind
from app.services.importers import mapping
from app.services.importers.base import ColumnMapping, ImportFailed
from app.services.importers.mapping import FieldSpec, FileTables, suggest
from app.services.importers.sheet import SheetImporter
from app.services.importers.tabular import Header
from tests.importers.helpers import HEADER, PEOPLE, Rows, save, workbook, xlsx

STATUS = FieldSpec(
    "status",
    (r"holat",),
    kind="status",
    codes={"tugatgan": (r"^oqishni tugatgan",), "ariza": (r"ariza",), "boshqa": ()},
)
NAME = FieldSpec("name", (r"f i sh",), required=True)
DATE = FieldSpec("added_on", (r"qoshilgan sana", r"sana"), kind="date")


def tables(folder: Path, content: bytes, specs: Sequence[FieldSpec]) -> FileTables:
    with mapping.open_tables(save(folder, content), specs) as source:
        return source


def guess(
    folder: Path, specs: Sequence[FieldSpec], header: Sequence[Any], *rows: Sequence[Any]
) -> dict[str, str]:
    source = tables(folder, xlsx(header, *rows), specs)
    return suggest(source.headers().values(), source.samples(), specs)


def headers(*titles: Any) -> list[Header]:
    return [Header(str(title).lower(), str(title), index, title) for index, title in enumerate(titles)]


# --- Guessing columns -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "header",
    [
        HEADER,
        ("Т/р", "Ф.И.Ш.", "Телефон рақами", "Танлаган курси", "Ваучер бўйича изоҳ"),
        ("№", "ФИО", "Номер телефона", "Курс", "Примечание"),
        ("No", "Full name", "Phone", "Course", "Comment"),
        ("T/r", "Familiya, ism, sharif", "Tel.", "Yo'nalish", "Izoh"),
        ("№", "Ism", "Raqami", "Kursi", "Vaucher"),
    ],
)
def test_sheet_columns_are_recognised_in_any_alphabet(tmp_path: Path, header: Sequence[str]) -> None:
    source = tables(tmp_path, xlsx(header, *PEOPLE), SheetImporter.fields)
    found = suggest(source.headers().values(), source.samples(), SheetImporter.fields)
    position = {key: item.index for key, item in source.headers().items()}
    places = {name: position[key] for name, key in found.items()}
    assert places == {"name": 1, "phone": 2, "course": 3, "note": 4}


def test_values_decide_between_equal_titles(tmp_path: Path) -> None:
    phone = FieldSpec("phone", (r"telefon",), kind="phone")
    row = ("Aliyev Vali", "bor", "00 111 11 11")
    assert guess(tmp_path, [phone], ("F.I.Sh.", "Telefon", "Telefon"), row) == {"phone": "telefon#2"}


def test_better_title_wins_over_better_values(tmp_path: Path) -> None:
    header = ("F.I.Sh.", "Boshlangan sana", "Qo'shilgan sana")
    rows = [("Aliyev Vali", "01.12.2026", "noma'lum"), ("Karimova Lola", "02.12.2026", "02.12.2026")]
    assert guess(tmp_path, [DATE], header, *rows) == {"added_on": "qoshilgan sana"}


def test_column_of_mistyped_numbers_is_still_the_phone_column(tmp_path: Path) -> None:
    phone = FieldSpec("phone", (r"telefon",), kind="phone")
    assert guess(tmp_path, [phone], ("F.I.Sh.", "Telefon"), ("Aliyev Vali", "00 111 11")) == {
        "phone": "telefon"
    }


@pytest.mark.parametrize("kind", ["phone", "date", "number"])
def test_title_is_not_believed_when_no_value_fits(tmp_path: Path, kind: mapping.FieldKind) -> None:
    spec = FieldSpec("field", (r"ustun",), kind=kind)
    assert guess(tmp_path, [spec], ("F.I.Sh.", "Ustun"), ("Aliyev Vali", "yo'q")) == {}
    assert guess(tmp_path, [spec], ("F.I.Sh.", "Ustun"), ("Aliyev Vali", None)) == {"field": "ustun"}


def test_phone_column_with_an_unknown_title_is_found_by_its_values(tmp_path: Path) -> None:
    specs = [NAME, FieldSpec("phone", (r"telefon",), kind="phone"), DATE]
    rows = [("Aliyev Vali", "00 111 11 11", "01.12.2026"), ("Karimova Lola", "00 222 22 22", "02.12.2026")]
    assert guess(tmp_path, specs, ("F.I.Sh.", "Bog'lanish", "Qachon"), *rows) == {
        "name": "f i sh",
        "phone": "boglanish",
    }


def test_one_column_serves_one_field_unless_it_is_shared(tmp_path: Path) -> None:
    first, second = FieldSpec("group", (r"guruh",)), FieldSpec("course", (r"guruh",))
    header, row = ("F.I.Sh.", "Guruh"), ("Aliyev Vali", "Massaj-1")
    assert guess(tmp_path, [first, second], header, row) == {"group": "guruh"}
    shared = FieldSpec("course", (r"guruh",), shared=True)
    assert guess(tmp_path, [first, shared], header, row) == {"group": "guruh", "course": "guruh"}


def test_required_field_gets_the_column_first(tmp_path: Path) -> None:
    optional, required = FieldSpec("a", (r"guruh",)), FieldSpec("b", (r"guruh",), required=True)
    header, row = ("F.I.Sh.", "Guruh"), ("Aliyev Vali", "1-A")
    assert guess(tmp_path, [optional, required], header, row) == {"b": "guruh"}


# --- Files with several sheets ----------------------------------------------------------------------------

GROUP_FIELDS = (
    NAME,
    FieldSpec("group", (r"guruh",), required=True),
    FieldSpec("starts_on", (r"boshlan",), kind="date"),
)
GROUPS: dict[str, Rows] = {
    "Guruhlar": [("Guruh raqami", "Boshlangan sana"), ("G-1", date(2026, 12, 1))],
    "12.2026": [("Davomat",), ("T/r", "Guruh raqami", "F.I.Sh.", "01.12.2026"), (1, "G-1", "Aliyev Vali", 4)],
    "Eslatma": [("Muhim telefonlar", "Kimniki"), ("00 111 11 11", "Direktor")],
}


def test_wizard_sees_the_columns_of_all_sheets_that_matter(tmp_path: Path) -> None:
    source = tables(tmp_path, workbook(GROUPS), GROUP_FIELDS)
    assert list(source.headers()) == ["guruh raqami", "boshlangan sana", "t r", "f i sh", "01 12 2026"]
    assert source.samples()["guruh raqami"] == ["G-1"]


def test_each_sheet_uses_the_columns_it_has(tmp_path: Path) -> None:
    chosen = {"name": "f i sh", "group": "guruh raqami", "starts_on": "boshlangan sana"}
    with mapping.open_tables(save(tmp_path, workbook(GROUPS)), GROUP_FIELDS) as source:
        groups, attendance, note = source.mapped(chosen)
        assert groups.columns == {"group": "guruh raqami", "starts_on": "boshlangan sana"}
        assert attendance.columns == {"name": "f i sh", "group": "guruh raqami"}
        assert (groups.has("group"), groups.has("group", "name"), note.columns) == (True, False, {})
        [record] = attendance.records()
        assert (record.row, record.text("name"), record.text("group")) == (3, "Aliyev Vali", "G-1")


def test_sheet_with_another_spelling_of_a_chosen_column(tmp_path: Path) -> None:
    """The August sheet says "Telefon raqami", the September sheet "Tel"; an unchosen field stays out."""
    content = workbook(
        {
            "Avgust": [HEADER, *PEOPLE],
            "Sentabr": [
                ("Ism familiya", "Tel", "Kurs", "Izoh"),
                ("Aliyev Ali", "00 555 55 55", "Massaj", "x"),
            ],
        }
    )
    source = tables(tmp_path, content, SheetImporter.fields)
    chosen = {"name": "f i sh", "phone": "telefon raqami", "course": "tanlagan kursi"}
    assert [table.columns for table in source.mapped(chosen)] == [
        chosen,
        {"name": "ism familiya", "phone": "tel", "course": "kurs"},
    ]


def test_sheets_without_a_header_are_named(tmp_path: Path) -> None:
    content = workbook({"Avgust": [HEADER, *PEOPLE], "Sentabr": PEOPLE, "Bo'sh": []})
    source = tables(tmp_path, content, SheetImporter.fields)
    assert ([table.name for table in source.tables], source.unreadable) == (["Avgust"], ["Sentabr"])


def test_file_without_any_table_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ImportFailed) as caught:
        tables(tmp_path, workbook({"Sentabr": PEOPLE}), SheetImporter.fields)
    assert caught.value.code == "header_not_found"


# --- Signature --------------------------------------------------------------------------------------------


def test_signature_ignores_order_and_day_columns() -> None:
    december = headers("T/r", "F.I.Sh.", "01.12.2026", "2-dekabr", 3, "Jami")
    january = headers("Jami", "F.I.Sh.", "T/r", "05.01.2027", date(2027, 1, 6))
    assert mapping.signature(december) == mapping.signature(january)


def test_signature_changes_with_the_columns() -> None:
    assert mapping.signature(headers("F.I.Sh.", "Telefon")) != mapping.signature(headers("F.I.Sh.", "Izoh"))


# --- Free-text statuses -----------------------------------------------------------------------------------

CITIZENS = [
    ("F.I.Sh.", "Holati"),
    ("Aliyev Vali", "Ўқишни тугатган"),
    ("Karimova Lola", "O'qishni tugatgan"),
    ("Umarov Said", "Ariza topshirgan"),
    ("Umarov Ali", None),
    ("Umarov Vali", "ЎҚИШНИ  ТУГАТГАН"),
]


def test_different_spellings_of_a_status_are_counted_together(tmp_path: Path) -> None:
    with mapping.open_tables(save(tmp_path, xlsx(*CITIZENS)), [NAME, STATUS]) as source:
        counts = mapping.count_values(source.mapped({"name": "f i sh", "status": "holati"}), "status")
        assert {key: (value.raw, value.count) for key, value in counts.items()} == {
            "oqishni tugatgan": ("Ўқишни тугатган", 3),
            "ariza topshirgan": ("Ariza topshirgan", 1),
        }
        assert mapping.count_values(source.mapped({"name": "f i sh"}), "status") == {}


def test_code_is_suggested_by_the_text() -> None:
    texts = ("oqishni tugatgan", "oqishni hali tugatmagan", "ariza topshirgan")
    assert [mapping.suggest_code(STATUS, text) for text in texts] == ["tugatgan", None, "ariza"]


def test_importer_reads_the_chosen_code() -> None:
    chosen = ColumnMapping({"status": "holati"}, {"status": {"oqishni tugatgan": "tugatgan"}})
    assert mapping.value_code(chosen, "status", "Ўқишни  тугатган.") == "tugatgan"
    assert mapping.value_code(chosen, "status", "Yangi holat") is None
    assert mapping.value_code(chosen, "status", None) is None
    assert mapping.value_code(chosen, "other", "x") is None
    assert mapping.value_code(None, "status", "x") is None


# --- Checking the answer ----------------------------------------------------------------------------------

COLUMNS = ("f i sh", "holati", "sana")
SPECS = (NAME, STATUS, DATE, FieldSpec("group", (), shared=True))


@pytest.mark.parametrize(
    ("columns", "error"),
    [
        ({"name": "f i sh", "nima": "sana"}, ("mapping_unknown_field", "nima")),
        ({"name": "familiya"}, ("mapping_unknown_header", "name")),
        ({"name": "sana", "added_on": "sana"}, ("mapping_header_used_twice", "added_on")),
        ({"status": "holati"}, ("mapping_field_required", "name")),
    ],
)
def test_wrong_columns_are_refused(columns: dict[str, str], error: tuple[str, str]) -> None:
    with pytest.raises(ApiError) as caught:
        mapping.check_columns(columns, COLUMNS, SPECS)
    assert (caught.value.status, caught.value.code, caught.value.params["field"]) == (422, *error)


def test_correct_columns_pass() -> None:
    mapping.check_columns({"name": "f i sh", "added_on": "sana", "group": "sana"}, COLUMNS, SPECS)


def test_codes_are_keyed_by_the_normalised_text() -> None:
    answers = {"status": {"Ўқишни тугатган": "tugatgan", "???": "boshqa"}}
    assert mapping.check_values(answers, SPECS) == {
        "status": {"oqishni tugatgan": "tugatgan", "???": "boshqa"}
    }


@pytest.mark.parametrize(
    ("values", "code"),
    [
        ({"name": {"x": "tugatgan"}}, "mapping_unknown_field"),
        ({"status": {"x": "bunday kod yo'q"}}, "mapping_unknown_code"),
    ],
)
def test_wrong_codes_are_refused(values: dict[str, dict[str, str]], code: str) -> None:
    with pytest.raises(ApiError) as caught:
        mapping.check_values(values, SPECS)
    assert caught.value.code == code


def test_options_are_completed_and_checked() -> None:
    defaults = {"full_snapshot": True, "other": False}
    assert mapping.check_options({"full_snapshot": False}, defaults) == {
        "full_snapshot": False,
        "other": False,
    }
    with pytest.raises(ApiError) as caught:
        mapping.check_options({"nima": True}, defaults)
    assert (caught.value.code, caught.value.params) == ("mapping_unknown_option", {"option": "nima"})


# --- Remembered answers -----------------------------------------------------------------------------------


def remember(db: Session, titles: Sequence[str], **answer: Any) -> ImportMapping:
    given: dict[str, Any] = {"columns": {}, "values": {}, "options": {}, "user_id": None} | answer
    return mapping.save_mapping(db, ImportKind.VOUCHER, headers(*titles), **given)


def test_answer_is_found_for_the_same_columns_only(db: Session) -> None:
    saved = remember(db, ("Ism", "Holat"), columns={"name": "ism"}, options={"full_snapshot": False})
    db.commit()
    assert mapping.find_mapping(db, ImportKind.VOUCHER, headers("Holat", "Ism")) is saved
    assert mapping.find_mapping(db, ImportKind.SHEET, headers("Holat", "Ism")) is None
    assert mapping.find_mapping(db, ImportKind.VOUCHER, headers("Holat")) is None
    assert (saved.headers, saved.columns, saved.options) == (
        ["Ism", "Holat"],
        {"name": "ism"},
        {"full_snapshot": False},
    )


def test_new_answer_replaces_the_old_one(db: Session) -> None:
    first = remember(db, ("Ism", "Holat"), columns={"name": "ism"})
    second = remember(db, ("Holat", "Ism"), columns={"name": "holat"})
    assert second is first
    assert first.columns == {"name": "holat"}


def test_known_columns_are_offered_for_a_changed_file(db: Session) -> None:
    assert mapping.remembered_columns(db, ImportKind.VOUCHER, ["ism"]) == {}
    remember(db, ("Ism", "Holat"), columns={"name": "ism", "status": "holat"})
    assert mapping.remembered_columns(db, ImportKind.VOUCHER, ["ism", "yangi"]) == {"name": "ism"}


def test_meaning_of_a_status_is_shared_by_all_files(db: Session) -> None:
    """A correction made for one set of columns must not come back wrong with another set."""
    old = remember(db, ("Ism", "Holat"), values={"status": {"a": "ariza", "b": "ariza"}})
    remember(db, ("Ism", "Holat", "Tuman"), values={"status": {"b": "tugatgan", "c": "boshqa"}})
    expected = {"status": {"a": "ariza", "b": "tugatgan", "c": "boshqa"}}
    assert mapping.remembered_values(db, ImportKind.VOUCHER) == expected
    assert old.value_map == expected
    assert mapping.remembered_values(db, ImportKind.SHEET) == {}
