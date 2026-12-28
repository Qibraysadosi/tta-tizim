"""Reading XLSX and CSV files: values, headers in untidy sheets, and files that must be refused."""

from __future__ import annotations

import io
import zipfile
from collections.abc import Iterator, Sequence
from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from app.services.importers import files, tabular
from app.services.importers.base import ImportFailed
from app.services.importers.cells import plain_row
from app.services.importers.tabular import (
    Cell,
    Record,
    Row,
    Sheet,
    Table,
    as_text,
    open_sheets,
    parse_date,
    parse_number,
    read_table,
)
from tests.importers.helpers import (
    HEADER,
    PEOPLE,
    as_excel_saves,
    csv_file,
    edit_archive,
    excel_time,
    save,
    workbook,
    xlsx,
)

HINTS = ((r"^f i sh|\bf i sh",), (r"telefon|^tel\b",), (r"\bkurs|yonalish",), (r"izoh",))
DEC_1 = date(2026, 12, 1)


def table_of(*rows: Sequence[Any], hints: tabular.Hints = HINTS) -> Table | None:
    """The table found in rows given as plain Python values."""

    def open_rows() -> Iterator[Row]:
        return map(plain_row, rows)

    return read_table(Sheet("Varaq", open_rows), hints)


def found(*rows: Sequence[Any], hints: tabular.Hints = HINTS) -> Table:
    table = table_of(*rows, hints=hints)
    assert table is not None
    return table


def keys(table: Table) -> list[str]:
    return [header.key for header in table.headers]


def read_file(folder: Path, content: bytes) -> dict[str, list[Row]]:
    with open_sheets(save(folder, content)) as sheets:
        return {sheet.name: list(sheet.open_rows()) for sheet in sheets}


def refusal(folder: Path, content: bytes) -> ImportFailed:
    with pytest.raises(ImportFailed) as caught:
        read_file(folder, content)
    return caught.value


# --- Values -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (excel_time(2026, 12, 1, 23, 59), DEC_1),
        (DEC_1, DEC_1),
        (46357, DEC_1),
        (46357.75, DEC_1),
        ("46357", DEC_1),
        ("01.12.2026", DEC_1),
        ("1.12.26", DEC_1),
        ("01/12/2026", DEC_1),
        ("01-12-2026", DEC_1),
        ("2026-12-01", DEC_1),
        ("2026/12/1", DEC_1),
        ("01.12.2026 10:15:00", DEC_1),
        ("2026-12-01T10:15:00+05:00", DEC_1),
        ("01.12.2026 г.", DEC_1),
        ("1-dekabr 2026-yil", DEC_1),
        ("2026-yil 1-dekabr", DEC_1),
        ("1 декабря 2026 г.", DEC_1),
        ("01 дек. 2026", DEC_1),
        ("1 декабрь 2026", DEC_1),
        ("Dec 1, 2026", DEC_1),
        ("9-sentabr 2026", date(2026, 9, 9)),
        ("9 сентября 2026", date(2026, 9, 9)),
        ("3 мая 2026", date(2026, 5, 3)),
        ("7 июля 2026", date(2026, 7, 7)),
        ("7-iyun 2026", date(2026, 6, 7)),
        ("12/25/2026", None),  # month first is refused, not guessed
        ("31.02.2026", None),
        ("dekabr 2026", None),
        ("2026", None),
        ("998001234567", None),
        ("Karimova", None),
        (12, None),
        (12.5, None),
        (float("nan"), None),
        (float("inf"), None),
        (None, None),
    ],
)
def test_parse_date(value: Cell, expected: date | None) -> None:
    assert parse_date(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (5, "5"),
        (1.1, "1.1"),
        ("1234", "1234"),
        ("12,5", "12.5"),
        ("12.5", "12.5"),
        ("1 234,56", "1234.56"),
        ("1\xa0234\u202f567", "1234567"),
        ("1,234.56", "1234.56"),
        ("1.234,56", "1234.56"),
        ("1.234.567", "1234567"),
        ("1,234", "1234"),
        ("1.234", "1.234"),
        ("0,125", "0.125"),
        ("12'000", "12000"),
        ("12 000 so'm", "12000"),
        ("12000 сўм", "12000"),
        ("$1.50", "1.50"),
        ("1.50 USD", "1.50"),
        ("4 soat", "4"),
        ("-5", "-5"),
        ("−5,5", "-5.5"),
        ("12 5", None),
        ("1,2,3", None),
        ("998 00 123 45 67", None),
        ("01.12.2026", None),
        ("kelmadi", None),
        ("3-guruh", None),
        ("", None),
        (float("nan"), None),
        (None, None),
        (DEC_1, None),
    ],
)
def test_parse_number(value: Cell, expected: str | None) -> None:
    assert parse_number(value) == (None if expected is None else Decimal(expected))


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, ""),
        ("Aliyev", "Aliyev"),
        (998001234567, "998001234567"),
        (998001234567.0, "998001234567"),
        (1.5, "1.5"),
        (DEC_1, "01.12.2026"),
        (excel_time(2026, 12, 1), "01.12.2026"),
        (excel_time(2026, 12, 1, 9, 5), "01.12.2026 09:05"),
    ],
)
def test_as_text(value: Cell, expected: str) -> None:
    assert as_text(value) == expected


# --- XLSX -------------------------------------------------------------------------------------------------


def _in_sheet(content: bytes, old: bytes, new: bytes) -> bytes:
    """The same XLSX file with one place of its first sheet changed."""
    return edit_archive(content, {"xl/worksheets/sheet1.xml": lambda part: part.replace(old, new)})


def test_xlsx_values_become_plain_types(tmp_path: Path) -> None:
    content = xlsx(
        (
            "  Aliyev \xa0",
            True,
            1.5,
            7,
            excel_time(2026, 12, 1, 9, 5),
            time(4, 0),
            timedelta(hours=26, minutes=5),
        ),
        ("#N/A", "", "   ", None, "oxiri", None),
    )
    assert read_file(tmp_path, content) == {
        "Varaq": [
            ("Aliyev", "TRUE", 1.5, 7, excel_time(2026, 12, 1, 9, 5), "4:00", "26:05"),
            (None, None, None, None, "oxiri"),
        ]
    }


def test_unexpected_cell_type_becomes_text() -> None:
    assert plain_row([Decimal("1.50"), None]) == ("1.50",)


def test_formulas_are_not_evaluated(tmp_path: Path) -> None:
    """openpyxl saves formulas without a result, so there is nothing to read; the formula never shows."""
    assert read_file(tmp_path, xlsx(("a", "=1+1", "b"))) == {"Varaq": [("a", None, "b")]}


def test_saved_formula_result_is_read(tmp_path: Path) -> None:
    content = _in_sheet(xlsx(("a", "=1+1")), b"<f>1+1</f><v></v>", b"<f>1+1</f><v>2</v>")
    assert read_file(tmp_path, content) == {"Varaq": [("a", 2)]}


def test_texts_from_the_shared_table(tmp_path: Path) -> None:
    content = as_excel_saves(xlsx(HEADER, *PEOPLE))
    assert read_file(tmp_path, content) == read_file(tmp_path, xlsx(HEADER, *PEOPLE))


def test_missing_rows_keep_their_numbers(tmp_path: Path) -> None:
    def put_far_below(sheet: Worksheet) -> None:
        sheet["B4"] = "pastda"

    assert read_file(tmp_path, xlsx(("tepada",), adjust=put_far_below)) == {
        "Varaq": [("tepada",), (), (), (None, "pastda")]
    }


def test_wrong_size_in_the_file_does_not_cut_the_sheet(tmp_path: Path) -> None:
    """Some programs write "A1" as the size of every sheet."""
    content = _in_sheet(xlsx(("a", "b"), ("c", "d")), b'ref="A1:B2"', b'ref="A1"')
    assert read_file(tmp_path, content) == {"Varaq": [("a", "b"), ("c", "d")]}


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (b"<sheetView ", b'<sheetView view="nimadir" '),
        (b"</worksheet>", b'<pageSetup orientation="qiya"/></worksheet>'),
        (
            b"<pageMargins ",
            b'<dataValidations count="1"><dataValidation type="x"/></dataValidations><pageMargins ',
        ),
    ],
    ids=["view", "page", "validation"],
)
def test_settings_that_openpyxl_does_not_know_do_no_harm(tmp_path: Path, old: bytes, new: bytes) -> None:
    content = _in_sheet(xlsx(("a", "b")), old, new)
    with pytest.raises(ValueError, match="Value must be one of"):
        list(load_workbook(io.BytesIO(content), read_only=True).worksheets[0].rows)
    assert read_file(tmp_path, content) == {"Varaq": [("a", "b")]}


def test_broken_styles_do_no_harm(tmp_path: Path) -> None:
    """Without styles a date cannot be told from a number, but a date field understands the number too."""
    content = xlsx(("Aliyev Vali", DEC_1))
    broken = edit_archive(content, {"xl/styles.xml": lambda part: part.replace(b"</styleSheet>", b"")})
    [[row]] = read_file(tmp_path, broken).values()
    assert row == ("Aliyev Vali", 46357)
    assert parse_date(row[1]) == DEC_1


def test_hidden_columns_and_sheets_are_not_read(tmp_path: Path) -> None:
    def hide(sheet: Worksheet) -> None:
        sheet.column_dimensions["B"].hidden = True
        if sheet.title == "Yashirin":
            sheet.sheet_state = "hidden"

    content = workbook(
        {"Ochiq": [("a", "maxfiy", "c"), ("d", "maxfiy", None)], "Yashirin": [("x",)]}, adjust=hide
    )
    assert read_file(tmp_path, content) == {"Ochiq": [("a", None, "c"), ("d",)]}


def test_very_wide_rows_are_cut(tmp_path: Path) -> None:
    [row] = read_file(tmp_path, xlsx([1] * (files.MAX_COLUMNS + 5)))["Varaq"]
    assert len(row) == files.MAX_COLUMNS


# --- Files that are refused -------------------------------------------------------------------------------


def _archive(**parts: bytes) -> bytes:
    target = io.BytesIO()
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, part in parts.items():
            archive.writestr(name.replace("__", "/"), part)
    return target.getvalue()


OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + bytes(504)


@pytest.mark.parametrize(
    ("content", "code"),
    [
        pytest.param(OLE + b"Workbook", "file_not_xlsx", id="xls"),
        pytest.param(OLE + "EncryptedPackage".encode("utf-16-le"), "file_has_password", id="password"),
        pytest.param(b"<html><table><tr><td>1</td></tr></table></html>", "file_not_xlsx", id="html"),
        pytest.param(b"\xef\xbb\xbf<?xml version='1.0'?><Workbook/>", "file_not_xlsx", id="xml"),
        pytest.param(b"%PDF-1.7\n\x00\x01\x02", "file_not_table", id="pdf"),
        pytest.param(b'{"a": 1}', "file_not_table", id="json"),
        pytest.param(_archive(**{"content.xml": b"<office/>"}), "file_not_xlsx", id="ods"),
        pytest.param(_archive(word__document=b"<w/>"), "file_not_table", id="docx"),
        pytest.param(b"PK\x03\x04 bu arxiv emas", "file_broken", id="torn zip"),
        pytest.param(xlsx(("a", "b"))[:-300], "file_broken", id="torn xlsx"),
        pytest.param(_archive(xl__workbook=b"<w/>"), "file_broken", id="no manifest"),
        pytest.param(_in_sheet(xlsx(("a",)), b"</row>", b"</rov>"), "file_broken", id="broken sheet"),
    ],
)
def test_unreadable_files_are_refused_with_a_reason(tmp_path: Path, content: bytes, code: str) -> None:
    assert refusal(tmp_path, content).code == code


def test_entity_expansion_is_refused(tmp_path: Path) -> None:
    """The "billion laughs" attack: a few lines of XML that grow to gigabytes."""
    bomb = b'<!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;">]><worksheet'
    content = _in_sheet(xlsx(("a",)), b"<worksheet", bomb)
    assert refusal(tmp_path, content).code == "file_broken"


def test_zip_bomb_is_refused_before_it_is_unpacked(tmp_path: Path) -> None:
    content = _archive(xl__workbook=b"0" * (files.SMALL_ENOUGH + 1))
    assert len(content) < 100_000
    assert refusal(tmp_path, content).code == "file_unpacks_too_large"


@pytest.mark.parametrize("limit", ["MAX_UNPACKED", "MAX_SHARED_STRINGS"])
def test_unpacked_size_is_limited(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, limit: str) -> None:
    monkeypatch.setattr(files, limit, 100)
    assert refusal(tmp_path, as_excel_saves(xlsx(HEADER, *PEOPLE))).code == "file_unpacks_too_large"


def test_absurd_row_number_does_not_hang(tmp_path: Path) -> None:
    """Rows that a file leaves out are filled in; here that would take a billion of them."""
    content = _in_sheet(xlsx(("a",)), b'<row r="1"', b'<row r="999999999"')
    assert refusal(tmp_path, content).code == "file_broken"


def test_number_of_rows_is_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tabular, "MAX_ROWS", 2)
    with pytest.raises(ImportFailed) as caught:
        list(found(HEADER, *PEOPLE).rows())
    assert (caught.value.code, caught.value.params) == ("too_many_rows", {"max": 2})


# --- CSV --------------------------------------------------------------------------------------------------

CSV_ROWS = (
    ("F.I.Sh.", "Телефон", "Izoh"),
    ("Алиев Вали", "+998 00 111 11 11, +998 00 222 22 22", 'dedi: "ertaga"\nkeladi'),
    ("Каримова Лола", "00 333 33 33; 00 444 44 44", ""),
)


@pytest.mark.parametrize("delimiter", [",", ";", "\t"])
@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "cp1251"])
def test_csv_encodings_and_delimiters(tmp_path: Path, encoding: str, delimiter: str) -> None:
    content = csv_file(*CSV_ROWS, delimiter=delimiter, encoding=encoding)
    assert read_file(tmp_path, content) == {
        "": [
            ("F.I.Sh.", "Телефон", "Izoh"),
            ("Алиев Вали", "+998 00 111 11 11, +998 00 222 22 22", 'dedi: "ertaga"\nkeladi'),
            ("Каримова Лола", "00 333 33 33; 00 444 44 44"),
        ]
    }


def test_csv_with_excel_separator_line(tmp_path: Path) -> None:
    [rows] = read_file(tmp_path, b"sep=;\r\nIsm;Izoh\r\nAli, Vali;x\r\n").values()
    assert rows == [("sep=",), ("Ism", "Izoh"), ("Ali, Vali", "x")]


def test_csv_encoding_is_judged_by_the_whole_file(tmp_path: Path) -> None:
    """The first Cyrillic letter may stand far below the part that is looked at first."""
    rows = [("Ism", "Izoh"), *[("Ali", "x" * 60)] * 20_000, ("Вали", "охири")]
    [content] = read_file(tmp_path, csv_file(*rows, encoding="cp1251")).values()
    assert content[-1] == ("Вали", "охири")


def test_csv_with_a_mark_stays_utf8_despite_a_broken_letter(tmp_path: Path) -> None:
    [rows] = read_file(tmp_path, "\ufeffIsm,Izoh\nВали,".encode() + b"\xd0\n").values()
    assert rows == [("Ism", "Izoh"), ("Вали", "\ufffd")]


def test_csv_blank_lines_keep_row_numbers_and_nul_is_dropped(tmp_path: Path) -> None:
    head = b"Ism,Izoh\r\n\r\nAli,x\r\n" + b"Vali,y\r\n" * 10_000
    [rows] = read_file(tmp_path, head + b"No\x00dir,z\r\n").values()
    assert rows[:3] == [("Ism", "Izoh"), (), ("Ali", "x")]
    assert rows[-1] == ("Nodir", "z")


def test_csv_with_an_endless_cell_is_broken(tmp_path: Path) -> None:
    content = b'Ism,Izoh\nAli,"' + b"x" * 200_000 + b"\n"
    assert refusal(tmp_path, content).code == "file_broken"


# --- Finding the header -----------------------------------------------------------------------------------

DATA = PEOPLE


@pytest.mark.parametrize(
    ("above", "below"),
    [
        pytest.param([], [], id="plain"),
        pytest.param([("Kursga yozilganlar",), ()], [], id="title and empty row"),
        pytest.param([("Ro'yxat: F.I.Sh., telefon, kurs, izoh",)], [], id="title that names the columns"),
        pytest.param([("Ro'yxat",) * 5], [], id="title repeated in every cell"),
        pytest.param([("Markaz:", "TTA", None, "Sana:", excel_time(2026, 12, 22))], [], id="wide preamble"),
        pytest.param([(None, None, "2026-yil dekabr"), (), ()], [(1, 2, 3, 4, 5)], id="numbering"),
        pytest.param([], [("А", "Б", 1, 2, 3)], id="numbering with letters"),
    ],
)
@pytest.mark.parametrize("hints", [HINTS, ()], ids=["known columns", "unknown columns"])
def test_header_is_found(above: list[Any], below: list[Any], hints: tabular.Hints) -> None:
    table = found(*above, HEADER, *below, *DATA, hints=hints)
    assert keys(table) == ["№", "f i sh", "telefon raqami", "tanlagan kursi", "vaucher boyicha izoh"]
    first = len(above) + 1 + len(below) + 1
    assert [number for number, _row in table.rows()] == [first, first + 1, first + 2]


def test_titles_are_kept_for_recognising_the_file() -> None:
    table = found(("Kursga yozilganlar", None, 2026), ("Dekabr",), HEADER, *DATA)
    assert table.titles == ("Kursga yozilganlar", "Dekabr")


def test_header_with_two_lines() -> None:
    table = found(
        ("№", "F.I.Sh.", "Aloqa", None, "Kurs"),
        (None, None, "telefon", "qo'shimcha", None),
        (1, "Aliyev Vali", "00 111 11 11", None, "Massaj"),
    )
    assert [(header.key, header.title) for header in table.headers] == [
        ("№", "№"),
        ("f i sh", "F.I.Sh."),
        ("aloqa telefon", "Aloqa telefon"),
        ("aloqa qoshimcha", "Aloqa qo'shimcha"),
        ("kurs", "Kurs"),
    ]
    assert table.first_row == 3


def test_attendance_header_with_days_below_a_group_title() -> None:
    table = found(
        ("Davomat",),
        ("T/r", "F.I.Sh.", "Kunlar", None, None, None, "Jami"),
        (None, None, 1, 2, 4, 5, None),
        (1, "Aliyev Vali", 4, 4, 0, 4, 12),
        (2, "Karimova Lola", 4, 4, 4, 4, 16),
    )
    assert keys(table) == ["t r", "f i sh", "1", "2", "4", "5", "jami"]
    assert [header.value for header in table.headers if header.is_day] == [1, 2, 4, 5]
    assert table.first_row == 4


@pytest.mark.parametrize(
    "days",
    [
        (1, 2, 4),
        (excel_time(2026, 12, 1), excel_time(2026, 12, 2), excel_time(2026, 12, 4)),
        ("01.12.2026", "02.12.2026", "04.12.2026"),
    ],
)
def test_attendance_header_without_any_other_number_column(days: tuple[Any, ...]) -> None:
    table = found(("F.I.Sh.", *days), ("Aliyev Vali", 4, 4, 0), ("Karimova Lola", 0, 4, 4))
    assert [header.is_day for header in table.headers] == [False, True, True, True]
    assert table.first_row == 2


def test_header_without_data() -> None:
    table = found(("Kursga yozilganlar",), HEADER)
    assert list(table.rows()) == []


def test_table_of_words_only() -> None:
    """Nothing but the position tells the header from the rows here."""
    table = found(("Bir", "Ikki"), ("olma", "anor"), ("nok", "uzum"), hints=())
    assert keys(table) == ["bir", "ikki"]


@pytest.mark.parametrize(
    "rows",
    [
        pytest.param([], id="empty sheet"),
        pytest.param(DATA, id="data without a header"),
        pytest.param([("Eslatma",), ("bu yerda jadval yo'q",)], id="text"),
        pytest.param([(1, 2), (3, 4)], id="numbers only"),
    ],
)
def test_sheets_without_a_header(rows: Any) -> None:
    assert table_of(*rows) is None


def test_data_row_that_mentions_more_columns_than_the_header_is_not_the_header() -> None:
    table = found(
        ("T/r", "Kim", "Qayerda", "Nima dedi"),
        (1, "Aliyev Vali", "Massaj kursi", "telefon o'chiq, izoh yo'q"),
        (2, "Karimova Lola", "Massaj kursi", "telefon o'chiq"),
    )
    assert keys(table) == ["t r", "kim", "qayerda", "nima dedi"]


def test_repeated_titles_get_numbers_and_unnamed_columns_are_ignored() -> None:
    table = found(("F.I.Sh.", "Telefon", None, "Telefon", "№"), ("Aliyev Vali", 1, "x", 2, 3))
    assert [(header.key, header.index) for header in table.headers] == [
        ("f i sh", 0),
        ("telefon", 1),
        ("telefon#2", 3),
        ("№", 4),
    ]


@pytest.mark.parametrize(
    "title",
    [
        "Паспорт серияси ва рақами",
        "Passport",
        "ЖШШИР",
        "JSHSHIR",
        "JShIR",
        "ПИНФЛ",
        "Shaxsiy identifikatsiya raqami",
        "Персональный номер",
        "СТИР",
        "ID-karta raqami",
    ],
)
def test_identity_documents_are_never_offered(title: str) -> None:
    table = found(("F.I.Sh.", title, "Telefon"), ("Aliyev Vali", "AA0000000", "00 111 11 11"))
    assert keys(table) == ["f i sh", "telefon"]
    assert "AA0000000" not in str(table.samples())


@pytest.mark.parametrize(
    ("title", "cells", "is_private"),
    [
        ("Sanasi", ["15.03.1998", "01.12.2004", "-"], True),
        ("Sanasi", [excel_time(1998, 3, 15), excel_time(2004, 12, 1), None], True),
        ("Sanasi", ["15.03.98", "01.12.75", "02.02.99"], True),  # read as 2098, 2075, 2099
        ("Yili", [1998, "2004", 1975], True),
        ("Sanasi", ["15.03.2026", "01.12.2026", "02.02.1999"], False),
        ("Sanasi", ["15.03.1026"], False),  # a typing error, the only row says nothing about the column
        ("O'quv yili", [2026, 2026, 2027], False),
        ("Ariza raqami", [1998, 1999, 2000], False),
        ("Sarf", [25000, "31000", 36500], False),  # as day numbers of Excel these are 1968, 1984 and 1999
    ],
)
def test_dates_of_birth_are_known_by_their_age(title: str, cells: list[Cell], is_private: bool) -> None:
    """Whoever agreed with every suggestion would store them as the day of the application."""
    rows = [(f"Aliyev Vali {chr(65 + n) * 3}", cell, 7) for n, cell in enumerate(cells)]
    table = found(("F.I.Sh.", title, "Soat"), *rows)
    assert len(table.headers) == (2 if is_private else 3)


# --- Rows -------------------------------------------------------------------------------------------------


def test_repeated_headers_totals_and_empty_rows_are_skipped() -> None:
    table = found(
        HEADER,
        DATA[0],
        (),
        HEADER,
        DATA[1],
        (None, "Jami:", 2),
        ("ЖАМИ 2 нафар",),
        ("Всего", None, 2),
        (3, "Jamilova Total", "00 444 44 44"),
    )
    assert [number for number, _row in table.rows()] == [2, 5, 9]


def test_long_cells_do_not_stall_the_reader() -> None:
    """Patterns that look simple can need hours for a cell with thousands of spaces."""
    gap = " " * 30_000
    table = found(("F.I.Sh.", "Telefon"), (f"Jami{gap}x", "00 111 11 11"), (f"telefon{gap}izoh" * 2, 1))
    assert len(list(table.rows())) == 2
    assert parse_number(f"1{gap}x") is None
    assert parse_date(f"1{gap}x") is None


def test_records_hold_only_the_mapped_columns() -> None:
    table = found(HEADER, DATA[0], (4, None, None, None, None), (5, "Aliyev"))
    records = list(table.records({"name": "f i sh", "note": "vaucher boyicha izoh", "extra": "yoq ustun"}))
    assert records == [
        Record(2, {"name": "Karimova Dilnoza Alisher qizi", "note": "vaucher olgan"}),
        Record(4, {"name": "Aliyev"}),
    ]
    assert (records[1].get("note"), records[1].text("note"), records[1].text("name")) == (None, "", "Aliyev")


def test_samples_are_different_values() -> None:
    table = found(HEADER, *DATA, HEADER, *DATA)
    samples = table.samples(limit=2)
    assert samples["tanlagan kursi"] == ["Massaj", "Kompyuter savodxonligi"]
    assert samples["vaucher boyicha izoh"] == ["vaucher olgan", "ariza berishi kerak"]


@pytest.mark.parametrize(
    ("title", "is_day"),
    [
        ("1", True),
        ("31", True),
        ("01.12", True),
        ("01.12.2026", True),
        ("1-dekabr", True),
        ("1 dekabr (dush)", True),
        ("5 авг", True),
        ("01.12 пн", True),
        (3, True),
        (DEC_1, True),
        ("Telefon 1", False),
        ("Dekabr", False),
        ("Jami", False),
        ("1-modul", False),
    ],
)
def test_day_columns(title: Cell, is_day: bool) -> None:
    table = found(("F.I.Sh.", "Telefon", title), ("Aliyev Vali", "00 111 11 11", "x"))
    assert table.headers[2].is_day is is_day


def test_large_workbook_is_streamed(tmp_path: Path) -> None:
    """The same file must be readable several times and partly: the wizard looks only at its beginning."""
    rows = [(number, f"Aliyev Vali {number}", "Massaj") for number in range(1, 2001)]
    with open_sheets(save(tmp_path, xlsx(("T/r", "F.I.Sh.", "Kurs"), *rows))) as [sheet]:
        table = read_table(sheet, HINTS)
        assert table is not None
        assert len(table.peeked) == tabular.PEEK_ROWS - 1
        assert next(iter(table.rows())) == (2, rows[0])
        assert [row for _number, row in table.rows()] == rows


def test_helper_workbooks_are_real_workbooks() -> None:
    assert load_workbook(io.BytesIO(xlsx(HEADER))).sheetnames == ["Varaq"]
