"""The list "Lidlar" as a file: the leads of the screen in their order, ready for a call (TZ 4.8, 4.10)."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from typing import Any

import pytest
from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.core.clock import to_local
from app.models import Lead, LeadPhone
from app.models.enums import LeadStatus, ParseState
from app.schemas.common import Page, PageQuery
from app.schemas.leads import LeadLine, LeadSearch, PeriodOf
from app.services.exports import documents
from app.services.lead_queries import find_lead_lines, find_leads
from app.services.metrics.filters import Filters
from tests.exports.world import SETTINGS, WEEK, World, december, refresh
from tests.factories import make_event, make_lead, phone

TITLES = (
    *("№", "Kelgan vaqti", "F.I.Sh.", "Telefon", "Kurs", "Tuman", "Yosh"),
    *("Manba", "Holat", "Operator", "Birinchi javob", "Izohlar soni"),
)


def table(
    db: Session, search: LeadSearch | None = None, filters: Filters = WEEK, *, full_phones: bool = True
) -> Worksheet:
    document = documents.leads_table(db, filters, search or LeadSearch(), full_phones=full_phones)
    stream = BytesIO()
    document.write(stream)
    book = load_workbook(stream)
    assert book.sheetnames == ["Lidlar"]
    return book.worksheets[0]


def rows(sheet: Worksheet) -> list[tuple[Any, ...]]:
    return list(sheet.iter_rows(values_only=True))


def lines(sheet: Worksheet) -> list[str]:
    """The rows below the titles as somebody reads them."""
    return [
        "|".join(f"{value:%d.%m %H:%M}" if isinstance(value, datetime) else str(value) for value in row)
        for row in rows(sheet)[1:]
    ]


def test_everybody_of_the_week(db: Session, world: World) -> None:
    sheet = table(db)
    assert rows(sheet)[0] == TITLES
    assert lines(sheet) == [
        "1|11.12 09:00|Sodiqov Bek|—|ingliz tili|—|—|meta_form|Holatsiz|—|—|0",
        "2|09.12 17:00|Rahimova Nodira|+998 00 000 00 05|SMM|Yunusobod|—|site|Rad etdi|Malika|10.12 10:00|0",
        "3|08.12 10:00|Olimov Jasur|—|Massaj|Yunusobod|—|meta_form|Holatsiz|Aziza|08.12 11:00|1",
        "4|07.12 12:00|Karimova Dilnoza|+998 00 000 00 01|SMM, Massaj|Yunusobod|—|meta_form|Keladi|Aziza|"
        "07.12 12:10|0",
        "5|07.12 11:00|Aliyev Vali|+998 00 000 00 02|SMM|Chilonzor|—|site|Ko'tarmadi|Malika|07.12 11:40|0",
        "6|07.12 10:00|Karimova Dilnoza|+998 00 000 00 01, +998 00 000 00 09|Massaj|Yunusobod|—|meta_form|"
        "Keladi|Aziza|07.12 10:20|1",
    ]


@pytest.mark.parametrize(
    ("search", "count"),
    [
        (LeadSearch(), 6),
        (LeadSearch(neglected=True), 1),
        (LeadSearch(neglected=False), 5),
        (LeadSearch(status=[LeadStatus.KELADI, "none"]), 4),
        (LeadSearch(q="dilnoza"), 2),
        (LeadSearch(q="0000001"), 2),
        (LeadSearch(by=PeriodOf.WORK, status=[LeadStatus.RAD_ETDI]), 1),
        (LeadSearch(duplicates=True), 1),
        (LeadSearch(in_voucher=True), 4),
        (LeadSearch(unrecognized=True), 1),
    ],
)
def test_the_leads_of_the_screen(db: Session, world: World, search: LeadSearch, count: int) -> None:
    """The same search gives the same leads in the same order, whatever is asked for."""
    advert = "Diqqat, yangi guruh ochildi"
    make_lead(db, "", received_at=december(9, "12:00"), raw_text=advert, parse_state=ParseState.UNRECOGNIZED)
    refresh(db)

    def shown(filters: Filters) -> list[tuple[Any, ...]]:
        page = find_leads(db, filters, search, SETTINGS, PageQuery(page_size=200), full_phones=True)
        return [
            (to_local(row.received_at).replace(tzinfo=None), row.full_name or row.excerpt)
            for row in page.items
        ]

    def saved(filters: Filters) -> list[tuple[Any, ...]]:
        return [row[1:3] for row in rows(table(db, search, filters))[1:]]

    assert len(saved(WEEK)) == count
    for districts in ((), (world.yunusobod, 0)):
        filters = Filters(WEEK.first, WEEK.last, district_ids=districts)
        assert saved(filters) == shown(filters)


def test_an_operator_chosen_as_a_filter(db: Session, world: World) -> None:
    of_malika = Filters(WEEK.first, WEEK.last, operator_ids=(world.malika,))
    assert [row[2] for row in rows(table(db, None, of_malika))[1:]] == ["Rahimova Nodira", "Aliyev Vali"]


def test_phones_are_masked_without_the_permission(db: Session, world: World) -> None:
    """Also inside the texts that stand in place of a name or a course."""
    make_lead(
        db,
        "",
        received_at=december(12, "10:00"),
        phones=[phone(7)],
        raw_text="Assalomu alaykum, 00 000 00 07 ga yozing",
        raw_course="SMM 00 000 00 08",
    )
    db.commit()
    masked = rows(table(db, full_phones=False))[1:]
    assert [row[3] for row in masked] == [
        *("+998 00 *** ** 07", "—", "+998 00 *** ** 05", "—", "+998 00 *** ** 01", "+998 00 *** ** 02"),
        "+998 00 *** ** 01, +998 00 *** ** 09",
    ]
    assert (masked[0][2], masked[0][4]) == ("Assalomu alaykum, 00 *** ** 07 ga yozing", "SMM 00 *** ** 08")
    assert rows(table(db))[1][2] == "Assalomu alaykum, 00 000 00 07 ga yozing"


def test_look(db: Session, world: World) -> None:
    sheet = table(db)
    assert (sheet.freeze_panes, sheet.auto_filter.ref, sheet.print_title_rows) == ("B2", "A1:L7", "$1:$1")
    assert (sheet.page_setup.orientation, sheet.page_setup.paperSize) == ("landscape", 9)
    assert sheet.oddHeader is not None
    assert sheet.oddHeader.left.text == "Lidlar, 2026-yil 7–13-dekabr"
    # Numbers and moments stay what they are, so that the file can be sorted by them; phones stay texts.
    text, count, moment = "@", "#,##0", "dd.mm.yyyy hh:mm"
    formats = [count, moment, text, text, text, text, count, text, text, text, moment, count]
    for row in (sheet[2], sheet[3]):
        assert [cell.number_format for cell in row] == formats
    # The buttons of the filter lie over the right end of the titles
    assert {cell.alignment.horizontal for cell in sheet[1]} == {"left"}
    kinds = ["n", "d", "s", "s", "s", "s", "s", "s", "s", "s", "d", "n"]  # the age of Nodira is a dash
    assert [cell.data_type for cell in sheet[3]] == kinds
    assert {cell.font.color.rgb for cell in sheet["I"][1:]} == {"000F2931"}


def test_strange_leads(db: Session, world: World) -> None:
    formula = '=HYPERLINK("http://example.com","Bosing")'
    evil = make_lead(db, "Karimov Ali", received_at=december(13, "13:00"), raw_course="+1\x0b@SUM(A1)\uffff")
    evil.full_name, evil.raw_district, evil.age = formula, "=1+1", 24
    two = make_lead(db, "Aliyeva Lola", received_at=december(13, "12:00"), phones=[phone(3)])
    # The first number of the card is mistyped: whoever calls takes the one that works first
    db.add(LeadPhone(lead_id=two.id, position=1, raw="00 12 34", e164=None))
    two.phones[0].position = 2
    make_lead(db, "", received_at=december(13, "11:00"))
    db.commit()
    db.expire_all()
    sheet = table(db)
    odd, second, empty = rows(sheet)[1:4]
    assert odd[2:7] == (formula, "—", "+1@SUM(A1)", "=1+1", 24)
    assert {sheet["C2"].data_type, sheet["E2"].data_type, sheet["F2"].data_type} == {"s"}
    assert second[3] == "+998 00 000 00 03, 00 12 34"
    assert empty[2:] == ("—",) * 5 + ("meta_form", "Holatsiz", "—", "—", 0)


@pytest.mark.parametrize(
    ("search", "filters", "name"),
    [
        (LeadSearch(), {}, "Lidlar 07.12.2026-13.12.2026.xlsx"),
        # The list for the call centre says what it is.
        (LeadSearch(neglected=True), {}, "Qarovsiz lidlar 07.12.2026-13.12.2026.xlsx"),
        (LeadSearch(neglected=False), {}, "Lidlar 07.12.2026-13.12.2026, filtr bilan.xlsx"),
        (
            LeadSearch(neglected=True, status=["none"]),
            {},
            "Qarovsiz lidlar 07.12.2026-13.12.2026, filtr bilan.xlsx",
        ),
        (LeadSearch(q="dilnoza"), {}, "Lidlar 07.12.2026-13.12.2026, filtr bilan.xlsx"),
        # Leads that somebody worked on in these days are others than those that came in them.
        (LeadSearch(by=PeriodOf.WORK), {}, "Lidlar 07.12.2026-13.12.2026, filtr bilan.xlsx"),
        (LeadSearch(), {"course_ids": (0,)}, "Lidlar 07.12.2026-13.12.2026, filtr bilan.xlsx"),
    ],
)
def test_the_name_of_the_file(
    db: Session, world: World, search: LeadSearch, filters: dict[str, Any], name: str
) -> None:
    document = documents.leads_table(db, Filters(WEEK.first, WEEK.last, **filters), search, full_phones=True)
    assert (document.file_name, document.first_day, document.last_day) == (name, WEEK.first, WEEK.last)


def test_long_lists_are_read_page_by_page(db: Session, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """A lead that arrives meanwhile shifts the pages: nobody may stand in the file twice."""
    whole = rows(table(db))
    asked = []

    def busy(*args: Any, **options: Any) -> Page[LeadLine]:
        paging: PageQuery = args[4]
        asked.append(paging.page)
        if paging.page == 2:
            make_event(db, make_lead(db, "Yangi Lid", received_at=december(13, "12:00")), LeadStatus.KELADI)
        return find_lead_lines(*args, **options)

    monkeypatch.setattr(documents, "ROWS_AT_ONCE", 2)
    monkeypatch.setattr(documents, "find_lead_lines", busy)
    assert rows(table(db)) == whole
    assert asked == [1, 2, 3, 4]


def test_nothing_or_too_much(db: Session, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    def refusal(search: LeadSearch) -> tuple[int, str, dict[str, Any]]:
        with pytest.raises(ApiError) as error:
            documents.leads_table(db, WEEK, search, full_phones=True)
        return error.value.status, error.value.code, error.value.params

    assert refusal(LeadSearch(q="hech kim")) == (422, "report_empty", {})
    monkeypatch.setattr(documents, "MAX_ROWS", 5)
    assert refusal(LeadSearch()) == (422, "report_too_large", {"max_rows": 5})
    assert db.query(Lead).count() == 11
