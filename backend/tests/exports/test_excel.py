"""The weekly report, opened again with openpyxl and compared with the hand-made week (see `world.py`)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from io import BytesIO
from typing import Any

import pytest
from openpyxl import Workbook, load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Course, ImportBatch, Match, Operator
from app.models.enums import ImportKind, ImportStatus, LeadStatus, MatchFlag, MatchRule
from app.services.app_settings import AppSettings, LeadSettings
from app.services.exports.excel import write_period_report
from app.services.exports.report_data import load_period_report
from app.services.metrics.filters import UNKNOWN, Filters
from tests.exports.world import SETTINGS, WEEK, World, december, end_group_history, refresh
from tests.factories import make_ad, make_course, make_event, make_lead, make_operator, tashkent

SHEETS = ["Xulosa", "Kunlar", "Operatorlar", "Kurslar", "Tumanlar", "Voronka", "Vaucher qamrovi"]
STATUSES = ["Keladi", "O'ylayapti", "Ko'tarmadi", "Rad etdi", "Raqam yo'q", "Holatsiz"]
STAGES = [
    "Lid",
    "Ishlov berildi",
    "Keladi",
    "Vaucher tizimida bor",
    "O'qiyapti yoki tugatgan",
    "Tugatgan",
]
NOT_COMPARED = "Davr hali to'liq emas, shuning uchun oldingi davr bilan solishtirilmadi."
ADS_NOTE = (
    "Reklama hisobi {} bo'yicha: davrning boshqa kunlari reklama faylida yo'q yoki lidlari yuklanmagan."
)
NO_WORK = "Bu davr uchun muhokama guruhi tarixi yuklanmagan, operatorlar ishi haqida ma'lumot yo'q."


def weekly(db: Session, filters: Filters = WEEK) -> Workbook:
    stream = BytesIO()
    write_period_report(load_period_report(db, filters, SETTINGS), "Haftalik hisobot", stream)
    return load_workbook(stream)


def rows(sheet: Worksheet) -> list[tuple[Any, ...]]:
    """The cells of a sheet without the empty ones at the end of a row and without empty rows."""
    filled = []
    for row in sheet.iter_rows(values_only=True):
        cells = [cell.date() if isinstance(cell, datetime) else cell for cell in row]
        while cells and cells[-1] is None:
            cells.pop()
        if cells:
            filled.append(tuple(cells))
    return filled


def charts(book: Workbook, title: str) -> list[Any]:
    sheet: Any = book[title]  # the type stubs do not know the list of charts
    return list(sheet._charts)


def about(*cells: Any) -> tuple[Any, ...]:
    """A row in which fractions may differ in the last digits."""
    return tuple(pytest.approx(cell) if isinstance(cell, float) else cell for cell in cells)


def minutes(count: int) -> timedelta:
    return timedelta(minutes=count)


def test_sheets_and_properties(db: Session, world: World) -> None:
    book = weekly(db)
    assert book.sheetnames == SHEETS
    assert book.properties.title == "Haftalik hisobot, 2026-yil 7–13-dekabr"
    assert book.properties.creator == "Sinov akademiyasi"


def test_summary(db: Session, world: World) -> None:
    table = rows(weekly(db)["Xulosa"])
    assert table[:-1] == [
        ("Haftalik hisobot",),
        ("Sinov akademiyasi",),
        ("Davr: 2026-yil 7–13-dekabr",),
        ("Oldingi davr: 2026-yil 30-noyabr – 6-dekabr",),
        ("Ma'lumot holati: 14.12.2026 09:00",),
        ("Ko'rsatkich", "Shu davr\n7–13-dekabr", "Oldingi davr\n30-noyabr – 6-dekabr", "O'zgarish"),
        ("Lidlar va ishlov berish",),
        ("Lidlar", 6, 3, 1),
        about("Odamlar", 5, 3, 2 / 3),
        ("Ishlov berilgan lidlar", 5, 2, 1.5),
        about("Ishlov berilgan ulush", 5 / 6, 2 / 3, 16.7),  # percentage points
        ("Qarovsiz lidlar (3 ish soatidan beri javobsiz)", 1, 1, 0),
        ("Holatlar taqsimoti",),
        ("Keladi", 2, 1, 1),
        ("O'ylayapti", 0, 0, "—"),
        ("Ko'tarmadi", 1, 1, 0),
        ("Rad etdi", 1, 0, "—"),
        ("Raqam yo'q", 0, 0, "—"),
        ("Holatsiz", 2, 1, 1),
        ("Birinchi javob vaqti",),
        # Working time: 10, 20, 40, 60 and 120 minutes; by the calendar the last one waited 17 hours.
        about("Mediana, ish vaqtida (soat:daqiqa)", minutes(40), minutes(30), 1 / 3),
        about("90-persentil, ish vaqtida (soat:daqiqa)", minutes(96), minutes(30), 2.2),
        about("Mediana, kalendar bo'yicha (soat:daqiqa)", minutes(40), minutes(30), 1 / 3),
        about("90-persentil, kalendar bo'yicha (soat:daqiqa)", minutes(636), minutes(30), 20.2),
        ("Javob vaqti ma'lum lidlar", 5, 2, 1.5),
        ("Vaucher tizimi",),
        ("Vaucher tizimida bor", 4, 1, 3),
        about("Vaucher qamrovi", 2 / 3, 1 / 3, 33.3),
        ("Shundan «tekshirib ko'ring»", 1, 0, "—"),
        ("Shundan «bir nechta nomzod»", 0, 0, "—"),
        ("Reklama (7–10-dekabr bo'yicha)",),
        ("Sarf", 18, 6, "—"),  # four days against six: not compared, like on the page "Reklama"
        about("Bitta lid narxi", 3.6, 2, 0.8),  # five leads until the 10th
        ("Bitta «keladi» narxi", 9, 6, 0.5),
        ("Bitta vaucher narxi", 4.5, 6, "—"),  # many matches are doubtful (QARORLAR 56)
        ("O'quvchilar",),
        ("Imtihonga qo'yilmaydiganlar", 1),
        ("Xavf ostida: imkonsiz", 1),
        ("Xavf ostida: shu sur'atda yetmaydi", 1),
        (ADS_NOTE.format("7–10-dekabr"),),
        ("Oldingi davrning reklama hisobi 1–6-dekabr bo'yicha.",),
        ("O'quvchilar soni hozirgi holat bo'yicha: oxirgi 30 kunda darsi bo'lgan guruhlar.",),
    ]
    assert table[-1][0].startswith("Hisobot tuzilgan vaqt: ")


def test_days(db: Session, world: World) -> None:
    table = rows(weekly(db)["Kunlar"])
    counts = ["Lidlar", "Birinchi arizalar", "Ishlov berilgan lidlar", "Ishlov berilgan ulush"]
    assert table[1] == ("Sana", "Hafta kuni", *counts, *STATUSES, "Vaucher tizimida bor", "Reklama sarfi, $")
    assert table[2:10] == [
        (date(2026, 12, 7), "dushanba", 3, 2, 3, 1, 2, 0, 1, 0, 0, 0, 3, 10),
        (date(2026, 12, 8), "seshanba", 1, 1, 1, 1, 0, 0, 0, 0, 0, 1, 0, 5),
        (date(2026, 12, 9), "chorshanba", 1, 1, 1, 1, 0, 0, 0, 1, 0, 0, 1, 0),
        (date(2026, 12, 10), "payshanba", 0, 0, 0, "—", 0, 0, 0, 0, 0, 0, 0, 3),
        (date(2026, 12, 11), "juma", 1, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, "—"),  # no more advert reports
        (date(2026, 12, 12), "shanba", 0, 0, 0, "—", 0, 0, 0, 0, 0, 0, 0, "—"),
        (date(2026, 12, 13), "yakshanba", 0, 0, 0, "—", 0, 0, 0, 0, 0, 0, 0, "—"),
        about("Jami", None, 6, 5, 5, 5 / 6, 2, 0, 1, 1, 0, 2, 4, 18),
    ]


def test_operators(db: Session, world: World) -> None:
    table = rows(weekly(db)["Operatorlar"])
    times = ("O'rtacha", "Mediana", "90-persentil")
    others = ("Izohlar", "Birinchi javob bergan lidlari", *times, *times)
    assert table[1] == ("Operator", "Ishlov bergan lidlari", *STATUSES, *others)
    aziza, malika = [minutes(30), minutes(20), minutes(52)], [minutes(80), minutes(80), minutes(112)]
    assert table[2:6] == [
        ("Aziza", 3, 2, 0, 0, 0, 0, 1, 1, 3, *aziza, *aziza),
        ("Malika", 2, 0, 0, 1, 1, 0, 0, 0, 2, *malika, minutes(530), minutes(530), minutes(922)),
        ("Noma'lum operator", 1, 0, 0, 0, 0, 0, 1, 1, 0, *["—"] * 6),
        # The lead of Aziza and the stranger is one lead.
        ("Jami", 5, 2, 0, 1, 1, 0, 1, 2, 5, minutes(50), minutes(40), minutes(96), *_total_calendar()),
    ]


def _total_calendar() -> list[timedelta]:
    return [minutes(230), minutes(40), minutes(636)]


def test_courses(db: Session, world: World) -> None:
    table = rows(weekly(db)["Kurslar"])
    counts = ["Odamlar", "Ishlov berilgan lidlar", "Ishlov berilgan ulush"]
    assert table[1] == ("Kurs", "Lidlar", "Oldingi davr", "O'zgarish", *counts, *STATUSES)
    assert table[2:7] == [
        ("SMM", 3, 0, "—", 3, 3, 1, 1, 0, 1, 1, 0, 0),
        ("Massaj", 2, 2, 0, 2, 2, 1, 1, 0, 0, 0, 0, 1),
        ("Vizaj", 0, 1, -1, 0, 0, "—", 0, 0, 0, 0, 0, 0),  # nobody wants it any more
        ("Tanilmagan kurs", 1, 0, "—", 1, 0, 0, 0, 0, 0, 0, 0, 1),
        about("Jami", 6, 3, 1, 5, 5, 5 / 6, 2, 0, 1, 1, 0, 2),  # five persons, not 3 + 2 + 0 + 1
    ]


def test_districts(db: Session, world: World) -> None:
    table = rows(weekly(db)["Tumanlar"])
    assert table[1][:3] == ("Tuman", "Viloyat", "Lidlar")
    assert table[2:6] == [
        ("Yunusobod", "Toshkent shahri", 4, 2, 1, 3, 4, 1, 2, 0, 0, 1, 0, 1),
        ("Chilonzor", "Toshkent shahri", 1, 1, 0, 1, 1, 1, 0, 0, 1, 0, 0, 0),
        ("Tanilmagan tuman", "—", 1, 0, "—", 1, 0, 0, 0, 0, 0, 0, 0, 1),
        about("Jami", None, 6, 3, 1, 5, 5, 5 / 6, 2, 0, 1, 1, 0, 2),
    ]


def test_funnel(db: Session, world: World) -> None:
    table = rows(weekly(db)["Voronka"])
    shares = ["Qadam konversiyasi", "Umumiy konversiya"]
    assert table[:7] == [
        ("Bosqich", "Soni", "Oldingi davr", "O'zgarish", "O'z soni", *shares),
        ("Lid", 6, 3, 1, 6, "—", 1),
        about("Ishlov berildi", 5, 2, 1.5, 5, 5 / 6, 5 / 6),
        about("Keladi", 4, 1, 3, 2, 0.8, 2 / 3),
        about("Vaucher tizimida bor", 4, 1, 3, 4, 1, 2 / 3),
        ("O'qiyapti yoki tugatgan", 3, 1, 2, 3, 0.75, 0.5),
        about("Tugatgan", 1, 0, "—", 1, 1 / 3, 1 / 6),
    ]
    assert table[9:] == [
        (None, "Soni", None, None, None, None, None, "Umumiy konversiya"),
        ("Kurs yoki manba", *STAGES, *STAGES[1:]),
        ("Kurslar",),
        about("SMM", 3, 3, 3, 3, 2, 1, 1, 1, 1, 2 / 3, 1 / 3),
        ("Massaj", 2, 2, 1, 1, 1, 0, 1, 0.5, 0.5, 0.5, 0),
        ("Tanilmagan kurs", 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        ("Manbalar",),
        ("meta_form", 4, 3, 2, 2, 2, 0, 0.75, 0.5, 0.5, 0.5, 0),
        ("site", 2, 2, 2, 2, 1, 1, 1, 1, 1, 0.5, 0.5),
    ]


def test_voucher_coverage(db: Session, world: World) -> None:
    assert rows(weekly(db)["Vaucher qamrovi"]) == [
        (
            "Kurs yoki tuman",
            "Lidlar",
            "Vaucher tizimida bor",
            "Vaucher qamrovi",
            "Shundan «tekshirib ko'ring»",
            "Shundan «bir nechta nomzod»",
        ),
        about("Jami", 6, 4, 2 / 3, 1, 0),
        ("Kurslar",),
        ("SMM", 3, 3, 1, 1, 0),
        ("Massaj", 2, 1, 0.5, 0, 0),
        ("Tanilmagan kurs", 1, 0, 0, 0, 0),
        ("Tumanlar",),
        ("Yunusobod", 4, 3, 0.75, 1, 0),
        ("Chilonzor", 1, 1, 1, 0, 0),
        ("Tanilmagan tuman", 1, 0, 0, 0, 0),
    ]


def test_several_candidates_stand_apart_from_those_to_be_checked(db: Session, world: World) -> None:
    """Vali of Chilonzor, SMM: two people fitted. Nodira has both flags and is only to be checked."""
    vali = db.scalars(select(Match).where(Match.rule == MatchRule.Q2A)).one()
    vali.flags = [MatchFlag.MULTIPLE]
    db.flush()
    book = weekly(db)
    summary, coverage = rows(book["Xulosa"]), rows(book["Vaucher qamrovi"])
    assert ("Shundan «tekshirib ko'ring»", 1, 0, "—") in summary
    assert ("Shundan «bir nechta nomzod»", 1, 0, "—") in summary
    assert coverage[1][-2:] == (1, 1)
    assert ("SMM", 3, 3, 1, 1, 1) in coverage
    assert ("Chilonzor", 1, 1, 1, 0, 1) in coverage


def test_look(db: Session, world: World) -> None:
    """Number formats, widths, titles that stay in sight, sorting buttons, printing on A4."""
    book = weekly(db)
    summary, days, operators = book["Xulosa"], book["Kunlar"], book["Operatorlar"]
    lines = {row[0].value: row[1:4] for row in summary.iter_rows()}

    def formats(name: str) -> list[str]:
        return [cell.number_format for cell in lines[name]]

    growth, points = "+0.0%;-0.0%;0.0%", '+0.0" punkt";-0.0" punkt";0.0" punkt"'
    assert formats("Odamlar") == ["#,##0", "#,##0", growth]
    assert formats("Vaucher qamrovi") == ["0.0%", "0.0%", points]
    assert formats("Mediana, ish vaqtida (soat:daqiqa)") == ["[h]:mm", "[h]:mm", growth]
    assert formats("Sarf") == ['#,##0.00" $"', '#,##0.00" $"', growth]
    assert days["A3"].number_format == "dd.mm.yyyy"

    assert {sheet.title: sheet.freeze_panes for sheet in book.worksheets} == {
        "Xulosa": None,
        "Kunlar": "B3",
        "Operatorlar": "B3",
        "Kurslar": "B3",
        "Tumanlar": "B3",
        "Voronka": "B1",
        "Vaucher qamrovi": "B2",
    }
    filters = {sheet.title: sheet.auto_filter.ref for sheet in book.worksheets if sheet.auto_filter.ref}
    assert filters == {  # the titles and the rows, but not the totals
        "Kunlar": "A2:N9",
        "Operatorlar": "A2:P5",
        "Kurslar": "A2:M6",
        "Tumanlar": "A2:N5",
    }
    pages: list[Any] = book.worksheets
    for sheet in pages:
        setup = sheet.page_setup
        orientation = "portrait" if sheet.title == "Vaucher qamrovi" else "landscape"
        assert (setup.orientation, int(setup.paperSize), setup.fitToWidth) == (orientation, 9, 1)
        assert sheet.sheet_properties.pageSetUpPr.fitToPage
        assert sheet.oddHeader.left.text == f"Haftalik hisobot, 2026-yil 7–13-dekabr · {sheet.title}"
        letters = map(get_column_letter, range(1, sheet.max_column + 1))
        assert all(sheet.column_dimensions[letter].width >= 9 for letter in letters)
    assert operators.column_dimensions["A"].width == pytest.approx(len("Noma'lum operator") * 1.1 + 4)


def test_titles_stand_on_every_printed_page(db: Session, world: World) -> None:
    """Forty courses take two pages, and without titles the second one would be nothing but numbers."""
    book = weekly(db)
    assert {sheet.title: sheet.print_title_rows for sheet in book.worksheets} == {
        "Xulosa": None,  # always a single page
        "Kunlar": "$1:$2",
        "Operatorlar": "$1:$2",
        "Kurslar": "$1:$2",
        "Tumanlar": "$1:$2",
        "Voronka": "$12:$13",  # the titles above belong to the short table of the six stages
        "Vaucher qamrovi": "$1:$1",
    }
    titles = [cell.value for cell in book["Voronka"][13]]
    assert titles == ["Kurs yoki manba", *STAGES, *STAGES[1:]]


def test_charts_hold_their_numbers(db: Session, world: World) -> None:
    """Viewers that do not read the tables show what is stored in the chart itself."""
    book = weekly(db)

    def series(sheet: str, chart: int) -> list[tuple[str, str, list[Any], list[Any]]]:
        found = []
        for one in charts(book, sheet)[chart].series:
            names = one.cat.strRef.strCache if one.cat.strRef else one.cat.numRef.numCache
            values = one.val.numRef
            found.append(
                (one.tx.v, values.f, [p.v for p in names.pt], [int(float(p.v)) for p in values.numCache.pt])
            )
        return found

    monday = (date(2026, 12, 7) - date(1899, 12, 30)).days
    week = [monday + offset for offset in range(7)]
    assert series("Xulosa", 0) == [
        ("Lidlar", "'Kunlar'!$C$3:$C$9", week, [3, 1, 1, 0, 1, 0, 0]),
        ("Keladi", "'Kunlar'!$G$3:$G$9", week, [2, 0, 0, 0, 0, 0, 0]),
    ]
    courses = ["SMM", "Massaj", "Vizaj", "Tanilmagan kurs"]
    assert series("Xulosa", 1) == [("Lidlar", "'Kurslar'!$B$3:$B$6", courses, [3, 2, 0, 1])]
    assert series("Voronka", 0) == [("Soni", "'Voronka'!$B$2:$B$7", STAGES, [6, 5, 4, 4, 3, 1])]
    # "O'qiyapti yoki tugatgan" takes two lines; the names beside it must not be left out for that.
    assert [charts(book, name)[-1].x_axis.tickLblSkip for name in ("Xulosa", "Voronka")] == [1, 1]


def test_an_unfinished_period_is_not_compared(db: Session, world: World) -> None:
    """By 9 o'clock on the 14th most of the last day is still missing. The previous numbers stay."""
    book = weekly(db, Filters(date(2026, 12, 8), date(2026, 12, 14)))
    summary = rows(book["Xulosa"])
    titles, *numbers = [row for row in summary if len(row) == 4]
    assert titles[3] == "O'zgarish"
    assert len(numbers) == 24
    assert {row[3] for row in numbers} == {"—"}
    assert ("Lidlar", 4, 6, "—") in numbers
    assert about("Ishlov berilgan ulush", 0.5, 5 / 6, "—") in numbers
    assert ("Vaucher tizimida bor", 1, 4, "—") in numbers
    assert summary[summary.index(numbers[-1]) + 5] == (NOT_COMPARED,)  # the first note, after the students
    assert [row[:4] for row in rows(book["Kurslar"])[1:7]] == [
        ("Kurs", "Lidlar", "Oldingi davr", "O'zgarish"),
        ("Massaj", 2, 3, "—"),
        ("SMM", 1, 2, "—"),
        ("Vizaj", 0, 1, "—"),
        ("Tanilmagan kurs", 1, 0, "—"),
        ("Jami", 4, 6, "—"),
    ]
    assert [(row[0], *row[2:5]) for row in rows(book["Tumanlar"])[1:6]] == [
        ("Tuman", "Lidlar", "Oldingi davr", "O'zgarish"),
        ("Yunusobod", 3, 4, "—"),
        ("Chilonzor", 0, 2, "—"),
        ("Tanilmagan tuman", 1, 0, "—"),
        ("Jami", 4, 6, "—"),
    ]
    assert [row[:4] for row in rows(book["Voronka"])[:7]] == [
        ("Bosqich", "Soni", "Oldingi davr", "O'zgarish"),
        ("Lid", 4, 6, "—"),
        ("Ishlov berildi", 2, 5, "—"),
        ("Keladi", 1, 4, "—"),
        ("Vaucher tizimida bor", 1, 4, "—"),
        ("O'qiyapti yoki tugatgan", 0, 4, "—"),
        ("Tugatgan", 0, 1, "—"),
    ]


def test_filters_are_named(db: Session, world: World) -> None:
    filters = Filters(
        WEEK.first, WEEK.last, course_ids=(UNKNOWN, world.smm), district_ids=(world.yunusobod, 999)
    )
    summary = rows(weekly(db, filters)["Xulosa"])
    named = "Filtrlar: kurs — Tanilmagan kurs, SMM; tuman — Yunusobod, № 999"
    assert summary[5] == (named,)
    assert ("Lidlar", 2, 0, "—") in summary
    assert ("Sarf", "—", "—", "—") in summary
    assert ("Reklama sarfini tanlangan filtr bo'yicha ajratib bo'lmaydi.",) in summary
    assert ("Bu songa filtrlardan faqat kurs ta'sir qiladi.",) in summary
    assert ("Imtihonga qo'yilmaydiganlar", 0) in summary  # Aliyeva studies massage
    assert ("Xavf ostida: imkonsiz", 1) in summary


def test_the_limit_of_neglect_comes_from_the_settings(db: Session, world: World) -> None:
    settings, stream = AppSettings(leads=LeadSettings(neglect_hours=7.5)), BytesIO()
    write_period_report(load_period_report(db, WEEK, settings), "Haftalik hisobot", stream)
    titles = [row[0] for row in rows(load_workbook(stream)["Xulosa"])]
    assert "Qarovsiz lidlar (7,5 ish soatidan beri javobsiz)" in titles


def test_operator_filter(db: Session, world: World) -> None:
    """Everything an operator has touched is processed by definition: a share of 100 % would tell nothing."""
    book = weekly(db, Filters(WEEK.first, WEEK.last, operator_ids=(world.malika,)))
    summary = rows(book["Xulosa"])
    assert ("Lidlar", 2, 1, 1) in summary
    assert ("Ishlov berilgan ulush", "—", "—", "—") in summary
    assert ("Qarovsiz lidlar (3 ish soatidan beri javobsiz)", "—", "—", "—") in summary
    assert (
        "Operator tanlanganda ishlov berilgan ulush va qarovsiz lidlar hisoblanmaydi: "
        "tegilmagan lid hech bir operatorniki emas.",
    ) in summary
    assert {row[5] for row in rows(book["Kunlar"])[2:10]} == {"—"}
    assert [row[0] for row in rows(book["Operatorlar"])[2:4]] == ["Malika", "Jami"]
    unknown = rows(weekly(db, Filters(WEEK.first, WEEK.last, operator_ids=(UNKNOWN,)))["Xulosa"])
    assert ("Filtrlar: operator — Noma'lum operator",) in unknown


def test_filter_that_nobody_fits(db: Session, world: World) -> None:
    """Leads came, but none for this course: these are real zeros."""
    nobody = make_course(db, "Payvandchi").id
    book = weekly(db, Filters(WEEK.first, WEEK.last, course_ids=(nobody,)))
    summary = rows(book["Xulosa"])
    assert ("Lidlar", 0, 0, "—") in summary
    assert ("Vaucher qamrovi", "—", "—", "—") in summary
    assert rows(book["Kurslar"])[2] == ("Jami", 0, 0, "—", 0, 0, "—", 0, 0, 0, 0, 0, 0)
    assert [len(charts(book, name)) for name in ("Xulosa", "Voronka")] == [1, 1]


def test_adverts_of_the_whole_period(db: Session, world: World) -> None:
    """The days behind the costs are only named when they are not the days of the report."""
    summary = rows(weekly(db, Filters(date(2026, 12, 8), date(2026, 12, 10)))["Xulosa"])
    assert ("Bitta lid narxi", 4, 3, "—") in summary  # 8 $ and two leads; 6 $ and two from the 1st to the 3rd
    assert ("Reklama",) in summary
    assert not any("reklama hisobi" in str(row[0]).lower() for row in summary)


def test_adverts_are_compared_like_on_their_page(db: Session, world: World) -> None:
    """QARORLAR 56: prices from a week on, the sum only when every day of both periods is covered."""
    make_ad(db, date(2026, 11, 30), "4.00")
    make_ad(db, date(2026, 12, 13), "2.00")
    db.commit()
    summary = rows(weekly(db)["Xulosa"])
    assert ("Sarf", 20, 10, 1) in summary
    assert not any("reklama hisobi" in str(row[0]).lower() for row in summary)
    assert ("Bitta vaucher narxi", 5, 10, "—") in summary
    one_day = rows(weekly(db, Filters(date(2026, 12, 8), date(2026, 12, 8)))["Xulosa"])
    assert ("Sarf", 5, 6, "—") in one_day
    assert ("Bitta lid narxi", 5, 6, "—") in one_day


def test_columns_are_wide_enough_for_the_amounts(db: Session, world: World) -> None:
    """In a column that is too narrow Excel shows ### in place of a number."""
    make_ad(db, date(2026, 12, 8), "12450300", currency="UZS")
    db.commit()
    sheet = weekly(db)["Kunlar"]
    title = next(cell for cell in sheet[2] if cell.value == "Reklama sarfi, so'm")
    assert sheet.column_dimensions[title.column_letter].width >= len("12 450 300 so'm") + 2


def test_times_are_rounded_like_in_the_panel(db: Session, world: World) -> None:
    """The format [h]:mm only cuts the seconds off: 754 seconds would be 12 minutes here and 13 in the PDF."""
    lead = make_lead(db, "Karimov Ali", received_at=december(12, "10:00"))
    aziz = make_operator(db, "Aziz")
    make_event(db, lead, operator=aziz, occurred_at=lead.received_at + timedelta(seconds=754), text="keladi")
    refresh(db)
    row = next(row for row in rows(weekly(db)["Operatorlar"]) if row[0] == "Aziz")
    assert row[10:] == (minutes(13),) * 6


def test_two_currencies(db: Session, world: World) -> None:
    make_ad(db, date(2026, 12, 8), "120000", currency="UZS")
    db.commit()
    book = weekly(db)
    summary = book["Xulosa"]
    amounts = [
        (row[0].value, row[1].value, row[1].number_format, row[2].value)
        for row in summary.iter_rows()
        if row[0].value in ("Sarf", "Bitta lid narxi")
    ]
    assert amounts == [
        ("Sarf", 18, '#,##0.00" $"', 6),
        ("Bitta lid narxi", 3.6, '#,##0.00" $"', 2),
        ("Sarf", 120000, '#,##0" so\'m"', "—"),
        ("Bitta lid narxi", 24000, '#,##0" so\'m"', "—"),
    ]
    days = rows(book["Kunlar"])
    assert days[1][-2:] == ("Reklama sarfi, $", "Reklama sarfi, so'm")
    assert days[3][-2:] == (5, 120000)
    assert days[9][-2:] == (18, 120000)


def test_empty_database(db: Session) -> None:
    book = weekly(db)
    summary = rows(book["Xulosa"])
    assert summary[1:6] == [
        ("Toshkent ta'lim akademiyasi",),
        ("Davr: 2026-yil 7–13-dekabr",),
        ("Oldingi davr: 2026-yil 30-noyabr – 6-dekabr",),
        ("Ma'lumot holati: —",),
        ("Bu davrda lid kelmagan yoki ma'lumot hali yuklanmagan.",),
    ]
    numbers = [row[1:] for row in summary[7:] if len(row) == 4]
    assert numbers == [("—", "—", "—")] * 24
    assert ("Imtihonga qo'yilmaydiganlar", "—") in summary
    assert ("Bu davrdagi reklama sarfi haqida ma'lumot yo'q.",) in summary
    assert (NOT_COMPARED,) not in summary  # there is nothing that could be compared
    empty = ("Bu davrda lid kelmagan yoki ma'lumot hali yuklanmagan.",)
    assert [rows(book[name]) for name in SHEETS[1:]] == [
        [(NO_WORK,) if name == "Operatorlar" else empty] for name in SHEETS[1:]
    ]
    assert not any(charts(book, name) for name in SHEETS)


def test_the_discussion_group_ends_before_the_channel(db: Session, world: World) -> None:
    """Whether the lead of the 11th was called is not known, so it is not neglected; a note says so."""
    neglected = "Qarovsiz lidlar (3 ish soatidan beri javobsiz)"
    assert (neglected, 1, 1, 0) in rows(weekly(db)["Xulosa"])
    end_group_history(db, december(10, "18:00"))
    summary = rows(weekly(db)["Xulosa"])
    assert (neglected, 0, 1, -1) in summary
    note = (
        "Reaksiya va izohlar 10.12.2026 18:00 gacha yuklangan, shuning uchun yana 1 ta lidga javob berilgani "
        "noma'lum. Ular «Qarovsiz lidlar» ga kirmaydi."
    )
    assert (note,) in summary
    days = {row[0]: row for row in rows(weekly(db)["Kunlar"])}
    assert days[date(2026, 12, 9)][4] == 1  # answered on the 10th
    assert days[date(2026, 12, 11)][:5] == (date(2026, 12, 11), "juma", 1, 1, "—")


def test_the_channel_without_its_discussion_group(db: Session) -> None:
    """The very first import: leads, but no reaction and no comment. "0 % processed, 1 neglected" would accuse
    the operators of something that nobody knows.
    """
    make_lead(db, "Karimova Dilnoza", received_at=december(7, "10:00"))
    refresh(db)
    book = weekly(db)
    summary = rows(book["Xulosa"])
    unknown = [row[0] for row in summary if len(row) == 4 and row[1] == "—"]
    assert unknown[:11] == [
        "Ishlov berilgan lidlar",
        "Ishlov berilgan ulush",
        "Qarovsiz lidlar (3 ish soatidan beri javobsiz)",
        *STATUSES,
        "Mediana, ish vaqtida (soat:daqiqa)",
        "90-persentil, ish vaqtida (soat:daqiqa)",
    ]
    assert "Javob vaqti ma'lum lidlar" in unknown
    assert (NO_WORK,) in summary
    assert rows(book["Operatorlar"]) == [(NO_WORK,)]
    assert rows(book["Kunlar"])[2][:12] == (date(2026, 12, 7), "dushanba", 1, 1, *["—"] * 8)
    assert rows(book["Kurslar"])[2] == ("Tanilmagan kurs", 1, "—", "—", 1, *["—"] * 8)
    assert [row[:2] for row in rows(book["Voronka"])[1:4]] == [
        ("Lid", 1),
        ("Ishlov berildi", "—"),
        ("Keladi", "—"),
    ]
    assert charts(book, "Xulosa")
    # A week in which nobody did anything is something else.
    make_event(db, make_lead(db, received_at=december(1, "10:00")))
    refresh(db)
    book = weekly(db)
    assert ("Ishlov berilgan lidlar", 0, 1, "—") in rows(book["Xulosa"])
    assert (NO_WORK,) not in rows(book["Xulosa"])
    assert rows(book["Operatorlar"]) == [("Bu davrda operatorlar ishi haqida ma'lumot yo'q.",)]


def test_adverts_that_are_newer_than_the_leads(db: Session, world: World) -> None:
    """The newest lead came on the 14th."""
    make_ad(db, date(2026, 12, 14), "2")
    make_ad(db, date(2026, 12, 16), "50")
    summary = rows(weekly(db, Filters(date(2026, 12, 11), date(2026, 12, 17)))["Xulosa"])
    assert [row[1] for row in summary if row[0] in ("Sarf", "Bitta lid narxi")] == [2, 1]  # bek, komil
    assert (ADS_NOTE.format("11–14-dekabr"),) in summary
    later = rows(weekly(db, Filters(date(2026, 12, 15), date(2026, 12, 21)))["Xulosa"])
    assert ("Bu davr lidlari hali yuklanmagan, shuning uchun reklama narxi hisoblanmadi.",) in later


def test_a_report_that_was_never_uploaded(db: Session, world: World) -> None:
    """Nobody knows what the 11th to the 13th cost, so their leads do not make the others look cheaper."""
    for first, last in ((1, 10), (14, 20)):
        summary = {"first_day": f"2026-12-{first:02}", "last_day": f"2026-12-{last}"}
        about = {"file_name": "hisobot.csv", "sha256": f"{first}", "summary": summary}
        db.add(ImportBatch(kind=ImportKind.ADS, status=ImportStatus.DONE, **about))
    make_ad(db, date(2026, 12, 14), "2")
    book = weekly(db, Filters(date(2026, 12, 8), date(2026, 12, 14)))
    for sheet in ("Xulosa", "Kunlar"):
        assert (ADS_NOTE.format("8–10-dekabr, 14-dekabr"),) in rows(book[sheet])


def test_one_lead_without_vouchers(db: Session) -> None:
    """A single lead on the last day of the period, and one reaction long ago."""
    make_lead(db, "Karimova Dilnoza", received_at=december(13, "10:00"))
    make_event(db, make_lead(db, received_at=tashkent("2026-10-01")))
    refresh(db)
    book = weekly(db)
    summary = rows(book["Xulosa"])
    assert ("Davr hali to'liq emas: raqamlar o'zgaradi.",) in summary
    assert ("Lidlar", 1, "—", "—") in summary  # nothing is known about the week before
    assert ("Vaucher tizimida bor", "—", "—", "—") in summary
    assert ("Vaucher ro'yxati hali yuklanmagan.",) in summary
    assert rows(book["Kurslar"])[2:4] == [
        ("Tanilmagan kurs", 1, "—", "—", 1, 0, 0, 0, 0, 0, 0, 0, 1),
        ("Jami", 1, "—", "—", 1, 0, 0, 0, 0, 0, 0, 0, 1),
    ]
    assert rows(book["Vaucher qamrovi"])[1] == ("Jami", 1, "—", "—", "—", "—")
    assert rows(book["Voronka"])[4] == ("Vaucher tizimida bor", "—", "—", "—", "—", "—", "—")
    bars = charts(book, "Voronka")[0].series[0].val.numRef.numCache
    assert [(point.idx, point.v) for point in bars.pt] == [(0, 1), (1, 0), (2, 0)]
    assert bars.ptCount == 6


def test_names_never_become_formulas(db: Session, world: World) -> None:
    formula = '=HYPERLINK("http://example.com","Bosing")'
    course, operator = db.get_one(Course, world.smm), db.get_one(Operator, world.aziza)
    course.name, operator.display_name = formula, "+998\x0b@SUM(1+1)"
    db.commit()
    book = weekly(db)
    for sheet, text in (("Kurslar", formula), ("Voronka", formula), ("Operatorlar", "+998@SUM(1+1)")):
        cells = [cell for row in book[sheet].iter_rows() for cell in row if cell.value == text]
        assert [(cell.data_type, cell.number_format) for cell in cells] == [("s", "@")]


def test_many_operators_with_long_names(db: Session, world: World) -> None:
    name = "Abdurahmonova Muhabbatxon Abdulazizjon qizi {}"  # 45 characters and a number
    lead = make_lead(
        db, "Karimov Ali", received_at=december(9, "10:00"), course_id=make_course(db, "Tikuv").id
    )
    for number in range(12):
        operator = make_operator(db, name.format(number))
        make_event(db, lead, LeadStatus.OYLAYAPTI, operator=operator, occurred_at=december(9, "11:00"))
    refresh(db)
    sheet = weekly(db)["Operatorlar"]
    names = [row[0] for row in rows(sheet)[2:-3]]
    others = ["Aziza", "Malika", "Noma'lum operator"]
    assert sorted(names[:-1]) == sorted([*others, *(name.format(n) for n in range(12))])
    assert names[-1] == "Jami"
    assert sheet.column_dimensions["A"].width == 48  # longer names go on in a second line
    assert sheet["A5"].alignment.wrap_text
