"""The daily summary, read back with pypdf and compared with the hand-made week (see `world.py`)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import NamedTuple

import pytest
from pypdf import PageObject, PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Course, Match, Operator, Organization
from app.models.enums import LeadStatus, MatchFlag, MatchRule
from app.services.app_settings import AppSettings, LeadSettings
from app.services.exports import look, pdf
from app.services.exports.pdf import WIDTH, write_daily_summary
from app.services.exports.report_data import DailySummary, load_daily_summary
from app.services.metrics.ads import AdCosts, AdSummary
from tests.exports.world import MONDAY, SETTINGS, World, december, end_group_history, refresh
from tests.factories import make_ad, make_course, make_event, make_lead, make_operator, phone


def read(summary: DailySummary) -> PdfReader:
    stream = BytesIO()
    write_daily_summary(summary, stream)
    return PdfReader(stream)


def lines(summary: DailySummary) -> list[str]:
    """The text as one reads it, line by line from edge to edge."""
    pages = read(summary).pages
    assert len(pages) == 1
    text = pages[0].extract_text(extraction_mode="layout")
    return [" ".join(line.split()) for line in text.splitlines() if line.strip()]


def daily(db: Session, day: date = MONDAY) -> DailySummary:
    return load_daily_summary(db, day, SETTINGS)


def test_a_day(db: Session, world: World) -> None:
    text = lines(daily(db))
    assert text[:-1] == [
        "Sinov akademiyasi",
        "2026-yil 7-dekabr",
        "Kunlik xulosa, dushanba",
        "Ma'lumot holati: 14.12.2026 09:00",
        "Lidlar oldingi kun 1",
        "↑ 200%",
        "3 2 kishi",
        "Keladi 2 Rad etdi 0",
        "O'ylayapti 0 Raqam yo'q 0",
        "Ko'tarmadi 1 Holatsiz 0",
        "Ishlov berilgan ulush Qarovsiz lidlar",
        "100% 0",
        "3 ta lid 3 ish soatidan beri javobsiz",
        "oldingi kun 0% oxirgi 30 kunda 1",  # Umid came on Sunday, nobody has called him
        "Vaucher qamrovi Bitta lid narxi",
        "100% 3,33 $",
        "3 ta lid sarf 10 $",
        "oxirgi 30 kunda 66,7%",
        "Imtihonga qo'yilmaydiganlar Xavf ostidagilar",
        "1 2",
        "guruhi tugagan, imkonsiz: 1",
        "soati yetmaydi shu sur'atda yetmaydi: 1",
        "Lidlar kurslar bo'yicha",
        "SMM 2",
        "Massaj 1",
        "Operatorlarning shu kungi ishi",
        "Ishlov bergan Keladi Javob vaqti",
        "Aziza 2 2 15 daqiqa",
        "Malika 1 0 40 daqiqa",
        "Jami 3 2 20 daqiqa",
        "Ishlov berilganlar ichida oldingi kunlarda kelganlari ham bor.",
        "Ikki operator ishlagan lid «Jami» qatorida bir marta sanaladi.",
        "Javob vaqti — ish vaqtida, mediana: lidlarning yarmi bundan",
        "ko'p kutmagan.",
    ]
    assert text[-1].startswith("TTA nazorat paneli · ")


def test_properties(db: Session, world: World) -> None:
    pdf = read(daily(db))
    assert pdf.metadata
    assert pdf.metadata.title == "Kunlik xulosa, 2026-yil 7-dekabr"
    assert (pdf.metadata.author, pdf.metadata.creator) == ("Sinov akademiyasi", "TTA nazorat paneli")
    assert pdf.pages[0].mediabox.width == WIDTH


def test_doubtful_matches_and_a_neglected_lead(db: Session, world: World) -> None:
    text = lines(daily(db, date(2026, 12, 9)))
    assert "1 tasini tekshirib ko'ring" in text
    assert "1 ta lid sarf haqida ma'lumot yo'q" in text
    assert "oldingi kun 100% oxirgi 30 kunda 1" in text
    assert text[-2] == "Bu kunda operatorlar ishi haqida ma'lumot yo'q."
    friday = lines(daily(db, date(2026, 12, 11)))
    assert "0% 1" in friday  # nothing processed, one neglected
    assert "Tanilmagan kurs 1" in friday


def test_a_lead_whose_answers_are_not_loaded_is_not_called_neglected(db: Session, world: World) -> None:
    """The group ends on the 10th, the channel on the 14th: whether the lead of the 11th was called is not
    known. The one of the 6th was not."""
    end_group_history(db, december(10, "18:00"))
    friday = " ".join(lines(daily(db, date(2026, 12, 11))))
    assert "Ishlov berilgan ulush Qarovsiz lidlar — —" in friday  # not "0%"
    assert "Keladi — Rad etdi —" in friday
    assert "oxirgi 30 kunda 1 yana 1 tasi noma'lum" in friday
    assert "Bu davr uchun muhokama guruhi tarixi yuklanmagan" in friday
    wednesday = " ".join(lines(daily(db, date(2026, 12, 9))))  # was over by then
    assert "oxirgi 30 kunda 1" in wednesday
    assert "noma'lum" not in wednesday


def test_the_limit_of_neglect_comes_from_the_settings(db: Session, world: World) -> None:
    text = lines(load_daily_summary(db, MONDAY, AppSettings(leads=LeadSettings(neglect_hours=7.5))))
    assert "3 ta lid 7,5 ish soatidan beri javobsiz" in text


def test_a_day_without_data(db: Session, world: World) -> None:
    text = lines(daily(db, date(2026, 12, 13)))
    assert text[4:9] == [
        "Bu kunda lid kelmagan yoki ma'lumot hali yuklanmagan.",
        "Lidlar oldingi kun —",
        "—",
        "Keladi — Rad etdi —",
        "O'ylayapti — Raqam yo'q —",
    ]
    assert "Lidlar kurslar bo'yicha" not in text


def test_an_unfinished_day_is_not_compared(db: Session, world: World) -> None:
    """By 9 o'clock the 14th has one lead; "100 % less than yesterday" would be nonsense."""
    make_lead(db, "Nurova Nargiza", received_at=december(13, "10:00"))
    make_lead(db, "Saidov Said", received_at=december(13, "11:00"))
    refresh(db)
    text = lines(daily(db, date(2026, 12, 14)))
    assert text[4:7] == ["Kun hali to'liq emas: raqamlar o'zgaradi.", "Lidlar oldingi kun 2", "1 1 kishi"]
    assert not any("↓" in line for line in text)
    finished = lines(daily(db, date(2026, 12, 8)))
    assert finished[4:7] == ["Lidlar oldingi kun 3", "↓ 66,7%", "1 1 kishi"]


def test_empty_database(db: Session) -> None:
    text = lines(daily(db))
    assert text[0] == "Toshkent ta'lim akademiyasi"
    assert text[3:5] == ["Ma'lumot holati: —", "Bu kunda lid kelmagan yoki ma'lumot hali yuklanmagan."]
    assert text.count("davomat yuklanmagan davomat yuklanmagan") == 1


def test_no_voucher_list_yet(db: Session) -> None:
    make_lead(db, "Karimova Dilnoza", received_at=december(7, "10:00"), phones=[phone(1)])
    refresh(db)
    text = lines(daily(db))
    assert "vaucher ro'yxati yuklanmagan sarf haqida ma'lumot yo'q" in text


def test_the_channel_without_its_discussion_group(db: Session) -> None:
    """Nothing is known about the operators, so nobody is told that they have called nobody."""
    make_lead(db, "Karimova Dilnoza", received_at=december(7, "10:00"), phones=[phone(1)])
    refresh(db)
    text = lines(daily(db, date(2026, 12, 7)))
    assert "Keladi — Rad etdi —" in text
    start = text.index("Ishlov berilgan ulush Qarovsiz lidlar")
    assert text[start + 1 : start + 4] == [
        "— —",
        "operator javoblari hali operator javoblari hali",
        "yuklanmagan yuklanmagan",
    ]
    assert text[-3:-1] == [
        "Bu davr uchun muhokama guruhi tarixi yuklanmagan,",
        "operatorlar ishi haqida ma'lumot yo'q.",
    ]


def test_several_candidates_and_adverts_without_leads(db: Session, world: World) -> None:
    vali = db.scalars(select(Match).where(Match.rule == MatchRule.Q2A)).one()
    vali.flags = [MatchFlag.MULTIPLE]
    make_ad(db, date(2026, 12, 15), "9")
    db.flush()
    assert "1 tasida bir nechta nomzod" in " ".join(lines(daily(db)))
    assert "lidlar hali yuklanmagan" in " ".join(lines(daily(db, date(2026, 12, 15))))  # they end on the 14th


def test_bars_are_as_long_as_their_numbers(
    db: Session, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Statuses: 2 "keladi", 1 "ko'tarmadi", 3 without. Courses: SMM 2, massage 1, not recognised 3."""
    for clock in ("13:00", "14:00", "15:00"):
        make_lead(db, f"Nurova {clock}", received_at=december(7, clock), raw_course="ingliz tili")
    refresh(db)
    statuses, courses, draw = [], [], pdf._Pen.box

    def box(pen: pdf._Pen, x: float, width: float, height: float, color: str, **options: float) -> None:
        if height == 16:
            statuses.append(width)
        elif color == look.SERIES:
            courses.append(width)
        draw(pen, x, width, height, color, **options)

    monkeypatch.setattr(pdf._Pen, "box", box)
    read(daily(db))
    assert [width / statuses[1] for width in statuses[:3]] == pytest.approx([2, 1, 3])
    assert courses[:3] == [80, 40, 120]


def test_the_apostrophe_of_uzbek_keyboards(db: Session, world: World) -> None:
    """U+02BB is not in the font; without it O'tkir would become Otkir."""
    db.get_one(Operator, world.aziza).display_name = "O\u02bbtkir G\u02bbaniyev"
    db.commit()
    assert "O\u2018tkir G\u2018aniyev 2 2 15 daqiqa" in lines(daily(db))


def with_costs(summary: DailySummary, *costs: AdCosts) -> DailySummary:
    """The same day with other adverts."""
    day = summary.heading.filters.first
    return replace(summary, today=replace(summary.today, ads=AdSummary(costs, None, day, day)))


def test_two_currencies(db: Session, world: World) -> None:
    dollars = AdCosts("USD", Decimal(10), Decimal("3.333"), None, None)
    soums = AdCosts("UZS", Decimal(120000), Decimal(40000), None, None)
    text = lines(with_costs(daily(db), dollars, soums))
    assert "100% 3,33 $" in text
    assert "3 ta lid sarf 10 $" in text
    # Too long for one line of a tile, and no number is parted from its unit.
    assert text[text.index("oxirgi 30 kunda 66,7% 40 000 so'm,") + 1] == "sarf 120 000 so'm"


class Piece(NamedTuple):
    """One piece of text on the page."""

    text: str
    x: float
    y: float
    size: float


def pieces(page: PageObject) -> list[Piece]:
    found = []

    def visit(text: str, _cm: list[float], matrix: list[float], _font: object, size: float) -> None:
        if text.strip():
            found.append(Piece(text.strip(), matrix[4], matrix[5], size))

    page.extract_text(visitor_text=visit)
    return found


@pytest.mark.parametrize(
    ("price", "shown", "size"),
    [
        ("125000", "125 000 so'm", 24),
        ("1250000", "1 250 000 so'm", 20),
        ("125000000", "125 000 000 so'm", 16),
    ],
)
def test_a_long_price_keeps_its_unit(db: Session, world: World, price: str, shown: str, size: int) -> None:
    """A smaller size, and the same line as the number in the tile beside it."""
    summary = with_costs(daily(db), AdCosts("UZS", Decimal("99000000"), Decimal(price), None, None))
    found = {piece.text.replace("\u00a0", " "): piece for piece in pieces(read(summary).pages[0])}
    assert found[shown].size == size
    assert found["sarf 99 000 000 so'm"].size == 11
    coverage = [piece for piece in found.values() if piece.text == "100%"][-1]
    assert found[shown].y == pytest.approx(coverage.y)


def test_nothing_is_too_small_for_a_phone(db: Session, world: World) -> None:
    """The page is 400 points wide and a phone 360: labels have 11 points, all other texts at least 12."""
    shown = [piece for day in (7, 14) for piece in pieces(read(daily(db, date(2026, 12, day))).pages[0])]
    assert {piece.text.replace("\u00a0", " ") for piece in shown if piece.size < 12} == {
        *("Ishlov berilgan ulush", "3 ta lid", "0 ta lid", "oldingi kun 0%", "oldingi kun —"),
        *("Qarovsiz lidlar", "3 ish soatidan beri javobsiz", "oxirgi 30 kunda 1", "oxirgi 30 kunda 2"),
        *("Vaucher qamrovi", "oxirgi 30 kunda 66,7%", "oxirgi 30 kunda 50%"),
        *("Bitta lid narxi", "sarf 10 $", "sarf haqida ma'lumot yo'q"),
        *("Imtihonga qo'yilmaydiganlar", "guruhi tugagan,", "soati yetmaydi"),
        *("Xavf ostidagilar", "imkonsiz: 1", "shu sur'atda yetmaydi: 1"),
        *("Ishlov bergan", "Keladi", "Javob vaqti"),
    }
    assert min(piece.size for piece in shown) == 11


def test_long_names_and_many_operators_stay_on_one_page(db: Session, world: World) -> None:
    db.get_one(
        Organization, 1
    ).name = "Sinov akademiyasi nodavlat ta'lim muassasasi mas'uliyati cheklangan jamiyat"
    course = make_course(db, "Videomontaj, mobilografiya va kontent yaratish asoslari kursi")
    lead = make_lead(db, "Karimov Ali", received_at=december(7, "10:00"), course_id=course.id)
    for number in range(12):
        name = f"Abdurahmonova{number} Muhabbatxon Abdulazizjon qizi"
        operator = make_operator(db, name)
        make_event(db, lead, LeadStatus.OYLAYAPTI, operator=operator, occurred_at=december(7, "11:00"))
    db.get_one(Course, world.smm).name = "Juda" + "uzun" * 20
    db.get_one(Operator, world.aziza).display_name = "Aziza 🌸 Каримова"
    db.get_one(Operator, world.malika).display_name = "🌸🌸"
    refresh(db)
    summary = daily(db)
    text = lines(summary)
    assert text[:2] == [
        "Sinov akademiyasi nodavlat ta'lim muassasasi mas'uliyati",
        "cheklangan jamiyat",
    ]
    assert sum(line.startswith("Abdurahmonova") for line in text) == 12
    assert (text.count("Muhabbatxon"), text.count("Abdulazizjon qizi")) == (12, 12)
    assert "Aziza Каримова 2 2 15 daqiqa" in text  # the font has no emoji
    assert "— 1 0 40 daqiqa" in text
    assert any(line.startswith("Judauzunuzun") and line.endswith("… 2") for line in text)

    page = read(summary).pages[0]
    height = float(page.mediabox.height)
    assert all(20 <= piece.x < WIDTH - 20 and 10 < piece.y < height for piece in pieces(page))


def test_a_name_is_cut_after_three_lines(db: Session, world: World) -> None:
    name = "Abdurahmonova Muhabbatxon Abdulazizjon qizi, qabul bo'limi, ikkinchi navbat"
    db.get_one(Operator, world.aziza).display_name = name
    db.commit()
    text = lines(daily(db))
    first = text.index("Abdurahmonova 2 2 15 daqiqa")
    assert text[first + 1 : first + 4] == ["Muhabbatxon", "Abdulazizjon qizi, qabul…", "Malika 1 0 40 daqiqa"]


@pytest.mark.parametrize("day", [7, 9, 11, 13, 14])
def test_the_page_is_as_high_as_its_text(db: Session, world: World, day: int) -> None:
    page = read(daily(db, date(2026, 12, day))).pages[0]
    lowest = min(piece.y for piece in pieces(page))
    assert 15 < lowest < 40
