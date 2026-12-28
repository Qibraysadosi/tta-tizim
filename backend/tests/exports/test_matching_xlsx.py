"""The matching table as a file: six columns, the filters of the page, text that stays text (TZ 4.6)."""

from __future__ import annotations

from io import BytesIO
from typing import Any

import pytest
from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.models import Lead, Match, SheetEnrollment, VoucherCitizen
from app.models.enums import MatchFlag, MatchRule, NameLevel
from app.schemas.common import PageQuery
from app.schemas.matching import MatchAnswer, MatchPage, MatchSearch, MatchSubject
from app.services.exports import documents
from app.services.lead_queries import find_matches
from app.services.metrics.filters import Filters
from tests.exports.world import WEEK, World, december
from tests.factories import make_lead, make_match, phone

TITLES = ("F.I.Sh.", "Telefon", "Kurs", "Bor / yo'q", "Qoida", "Belgi")


def table(
    db: Session, search: MatchSearch | None = None, filters: Filters = WEEK, *, full_phones: bool = True
) -> Worksheet:
    document = documents.matching_table(db, filters, search or MatchSearch(), full_phones=full_phones)
    stream = BytesIO()
    document.write(stream)
    book = load_workbook(stream)
    assert book.sheetnames == ["Vaucher solishtirish"]
    return book.worksheets[0]


def rows(sheet: Worksheet) -> list[tuple[Any, ...]]:
    return list(sheet.iter_rows(values_only=True))


def test_everybody_of_the_week(db: Session, world: World) -> None:
    assert rows(table(db)) == [
        TITLES,
        ("Sodiqov Bek", "—", "ingliz tili", "yo'q", None, None),
        (
            "Rahimova Nodira",
            "+998 00 000 00 05",
            "SMM",
            "bor",
            "Q3 ism va kurs",
            "tekshirib ko'ring, bir nechta nomzod",
        ),
        ("Olimov Jasur", "—", "Massaj", "yo'q", None, None),
        ("Karimova Dilnoza", "+998 00 000 00 01", "SMM, Massaj", "bor", "Q1 ism-familiya", None),
        ("Aliyev Vali", "+998 00 000 00 02", "SMM", "bor", "Q2a ism va telefon", None),
        (
            "Karimova Dilnoza",
            "+998 00 000 00 01, +998 00 000 00 09",
            "Massaj",
            "bor",
            "Q1 ism-familiya",
            None,
        ),
    ]


def test_phones_are_masked_without_the_permission(db: Session, world: World) -> None:
    phones = [row[1] for row in rows(table(db, full_phones=False))[1:]]
    first, second = "+998 00 *** ** 01", "+998 00 *** ** 09"
    assert phones == ["—", "+998 00 *** ** 05", "—", first, "+998 00 *** ** 02", f"{first}, {second}"]


def test_filters_and_search_of_the_page(db: Session, world: World) -> None:
    def names(search: MatchSearch, filters: Filters = WEEK) -> list[str]:
        return [row[0] for row in rows(table(db, search, filters))[1:]]

    assert names(MatchSearch(result=MatchAnswer.NOT_FOUND)) == ["Sodiqov Bek", "Olimov Jasur"]
    assert names(MatchSearch(result=MatchAnswer.CHECK)) == ["Rahimova Nodira"]
    assert names(MatchSearch(rule=[MatchRule.Q2A])) == ["Aliyev Vali"]
    assert names(MatchSearch(q="dilnoza")) == ["Karimova Dilnoza"] * 2
    in_chilonzor = Filters(WEEK.first, WEEK.last, district_ids=(world.chilonzor,))
    assert names(MatchSearch(), in_chilonzor) == ["Aliyev Vali"]


def test_look(db: Session, world: World) -> None:
    sheet = table(db)
    assert (sheet.freeze_panes, sheet.auto_filter.ref, sheet.print_title_rows) == ("B2", "A1:F7", "$1:$1")
    assert (sheet.page_setup.orientation, sheet.page_setup.paperSize) == ("landscape", 9)
    widths = [sheet.column_dimensions[letter].width for letter in "ABCDEF"]
    assert widths == [42, 40, 36, 14, 22, 38]
    assert {cell.number_format for row in sheet.iter_rows() for cell in row} == {"@"}
    colors = [cell.font.color.rgb for cell in sheet["D"][1:4]]  # yo'q, bor, yo'q
    assert colors == ["00AC281B", "0003663E", "00AC281B"]
    assert {cell.font.color.rgb for cell in sheet["A"][1:]} == {"000F2931"}


def test_rows_of_the_sheet(db: Session, world: World) -> None:
    for number, name in ((3, "Saidova Lola"), (2, "Umarov Aziz")):
        row = SheetEnrollment(
            row_key=f"r{number}",
            sheet_name="Yozilganlar",
            row_number=number,
            raw_name=name,
            full_name=name,
            name_level=NameLevel.FIRST_LAST,
            raw_phone="00 000 00",
            course_id=world.massaj,
        )
        db.add(row)
    db.commit()
    document = documents.matching_table(db, WEEK, MatchSearch(subject=MatchSubject.SHEET), full_phones=True)
    assert (document.first_day, document.last_day) == (None, None)  # the sheet knows no dates
    in_chilonzor = Filters(WEEK.first, WEEK.last, district_ids=(world.chilonzor,))
    whole = documents.matching_table(
        db, in_chilonzor, MatchSearch(subject=MatchSubject.SHEET), full_phones=True
    )
    assert "filtr" not in whole.file_name  # nor districts: such a filter leaves nobody out
    assert rows(table(db, MatchSearch(subject=MatchSubject.SHEET)))[1:] == [
        ("Umarov Aziz", "00 000 00", "Massaj", "yo'q", None, None),
        ("Saidova Lola", "00 000 00", "Massaj", "yo'q", None, None),
    ]


def test_no_voucher_list_yet(db: Session, world: World) -> None:
    db.execute(delete(Match))
    db.execute(update(Lead).values(course_id=None))
    db.execute(delete(VoucherCitizen))
    db.commit()
    assert rows(table(db))[2] == ("Rahimova Nodira", "+998 00 000 00 05", "—", "—", None, None)


def test_strange_leads(db: Session, world: World) -> None:
    formula = '=HYPERLINK("http://example.com","Bosing")'
    nameless = make_lead(db, "", received_at=december(13, "12:00"), phones=[phone(7)])
    make_match(db, nameless, flags=[MatchFlag.NO_NAME, MatchFlag.MULTIPLE])  # several, but nobody found
    strange = make_lead(
        db, "Karimov Ali", received_at=december(13, "13:00"), raw_course="+1\x0b@SUM(A1)\uffff"
    )
    strange.full_name = formula
    db.commit()
    sheet = table(db)
    assert rows(sheet)[1:3] == [
        (formula, "—", "+1@SUM(A1)", "yo'q", None, None),
        ("—", "+998 00 000 00 07", "—", "yo'q", None, "ism yo'q"),
    ]
    assert {sheet["A2"].data_type, sheet["C2"].data_type} == {"s"}


def test_long_tables_are_read_page_by_page(
    db: Session, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A lead that arrives meanwhile shifts the pages: nobody may stand in the file twice."""
    whole = rows(table(db))
    asked = []

    def busy(*args: Any, **options: Any) -> MatchPage:
        paging: PageQuery = args[4]
        asked.append(paging.page)
        if paging.page == 2:
            make_lead(db, "Yangi Lid", received_at=december(13, "12:00"))
        return find_matches(*args, **options)

    monkeypatch.setattr(documents, "ROWS_AT_ONCE", 2)
    monkeypatch.setattr(documents, "find_matches", busy)
    assert rows(table(db)) == whole
    assert asked == [1, 2, 3, 4]


def test_nothing_or_too_much(db: Session, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    def refusal(search: MatchSearch) -> tuple[int, str, dict[str, Any]]:
        with pytest.raises(ApiError) as error:
            documents.matching_table(db, WEEK, search, full_phones=True)
        return error.value.status, error.value.code, error.value.params

    assert refusal(MatchSearch(q="hech kim")) == (422, "report_empty", {})
    monkeypatch.setattr(documents, "MAX_ROWS", 5)
    assert refusal(MatchSearch()) == (422, "report_too_large", {"max_rows": 5})
