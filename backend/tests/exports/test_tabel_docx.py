"""The attendance sheet, opened again with python-docx."""

from __future__ import annotations

from calendar import monthrange
from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from io import BytesIO

import pytest
from docx import Document
from docx.document import Document as WordDocument
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.table import _Row

from app.schemas.indicators import NamedDistrict
from app.services.app_settings import TabelSettings
from app.services.exports.tabel_docx import district_line, write_tabel
from app.services.metrics.tabel import TabelData, TabelDay, TabelRow

SIGNERS = TabelSettings()
LONG_NAME = "Muhammadsodiqov Abdulbosit Muhammadyusuf o'g'li"  # 47 characters


def month(year: int, number: int, students: Iterable[tuple[str, dict[int, str]]]) -> TabelData:
    """`students` are names with the hours by day of the month."""
    days = [date(year, number, day) for day in range(1, monthrange(year, number)[1] + 1)]
    rows = []
    for position, (name, by_day) in enumerate(students):
        hours = tuple(Decimal(by_day[day.day]) if day.day in by_day else None for day in days)
        rows.append(TabelRow(position, name, hours, sum(filter(None, hours), Decimal(0))))
    return TabelData(year, number, tuple(TabelDay(day, day.weekday() >= 5) for day in days), tuple(rows))


def sheet(
    data: TabelData,
    signers: TabelSettings = SIGNERS,
    districts: str = "barchasi",
    as_of: date | None = None,
) -> WordDocument:
    stream = BytesIO()
    write_tabel(data, as_of, districts, signers, "Sinov akademiyasi", stream)
    return Document(stream)


def cells(row: _Row) -> list[str]:
    """Texts of the cells; one that spans several columns counts once."""
    return ["".join(text.text or "" for text in cell.iter(qn("w:t"))) for cell in row._tr.tc_lst]


def is_grey(row: _Row) -> list[bool]:
    return [bool(cell.xpath("w:tcPr/w:shd[@w:fill='D9D9D9']")) for cell in row._tr.tc_lst]


DECEMBER = month(
    2026,
    12,
    [
        ("Aliyev Vali Karim o'g'li", {1: "4.00", 2: "0.00", 3: "6.50"}),
        ("O'rinova Guli", {31: "2.00"}),
        ("Choriyev Jasur & <Bek>", {5: "12.75", 31: "4.00"}),
    ],
)


def test_page_and_text_around_the_table() -> None:
    document = sheet(DECEMBER, districts="Yunusobod (Toshkent shahri)")
    section = document.sections[0]
    assert section.orientation == WD_ORIENT.LANDSCAPE
    assert section.page_width
    assert section.page_height
    assert (round(section.page_width.cm, 1), round(section.page_height.cm, 1)) == (29.7, 21.0)
    assert [paragraph.text for paragraph in document.paragraphs] == [
        "TASDIQLAYMAN",
        "Direktor",
        "\t M. K. Karimbekova",  # the tab draws the line for the signature
        "«____» __________________ 20____-yil",
        "Sinov akademiyasi",
        "DAVOMAT TABELI",
        "2026-yil dekabr oyi",
        "Tuman (shahar): Yunusobod (Toshkent shahri)",
        "",
    ]
    indents = [paragraph.paragraph_format.left_indent for paragraph in document.paragraphs[:4]]
    assert all(indent is not None and indent.cm > 17 for indent in indents)  # top right
    assert section.footer.paragraphs[0].text.startswith("Davomat tabeli, 2026-yil dekabr\t")
    fields = section.footer.paragraphs[0]._p.xpath("w:fldSimple/@w:instr")
    assert fields == ["PAGE", "NUMPAGES"]
    assert document.styles["Normal"].font.name == "Times New Roman"
    properties = document.core_properties
    assert (properties.title, properties.author) == ("Davomat tabeli, 2026-yil dekabr", "Sinov akademiyasi")


def test_a_month_that_is_not_over_says_how_far_it_is_filled_in() -> None:
    """Under the heading, so that nobody signs three weeks for the whole month."""
    document = sheet(DECEMBER, as_of=date(2026, 12, 22))
    assert [
        (p.text, p.paragraph_format.space_before, p.paragraph_format.space_after)
        for p in document.paragraphs[4:9]
    ] == [
        ("Sinov akademiyasi", Pt(8), None),
        ("DAVOMAT TABELI", None, None),
        ("2026-yil dekabr oyi", None, None),
        ("2026-yil 22-dekabr holatiga ko'ra", None, None),
        ("Tuman (shahar): barchasi", None, Pt(6)),
    ]
    assert len(document.paragraphs) == len(sheet(DECEMBER).paragraphs) + 1


def test_lines_are_as_high_as_their_text() -> None:
    """With the spacing of the template, 1.15, the signature of a group of 25 stands on a second page."""
    document = sheet(DECEMBER)
    assert document.styles["Normal"].paragraph_format.line_spacing == 1.0
    # The paragraph that has to follow the table is hidden: it would open an empty page behind a full one.
    assert document.paragraphs[-1]._p.xpath("w:pPr/w:rPr/w:vanish")


def test_table() -> None:
    titles, numbers, *students, signature = sheet(DECEMBER).tables[0].rows
    assert cells(titles) == ["T/R", "F.I.Sh.", "Oy kunlari (qatnashgan soati)", "JAMI"]
    assert cells(numbers) == ["", "", *map(str, range(1, 32)), ""]
    nothing = [""] * 31
    assert [cells(row) for row in students] == [
        ["1", "Aliyev Vali Karim o'g'li", "4", "0", "6,5", *nothing[3:], "10,5"],
        ["2", "O'rinova Guli", *nothing[1:], "2", "2"],
        ["3", "Choriyev Jasur & <Bek>", *nothing[:4], "12,75", *nothing[6:], "4", "16,75"],
    ]
    assert cells(signature) == ["Mas'ul xodim  (imzo)   (F.I.Sh.)"]


@pytest.mark.parametrize(
    ("year", "number", "days", "weekend"),
    [
        (2026, 2, 28, [1, 7, 8, 14, 15, 21, 22, 28]),
        (2028, 2, 29, [5, 6, 12, 13, 19, 20, 26, 27]),
        (2026, 11, 30, [1, 7, 8, 14, 15, 21, 22, 28, 29]),
        (2026, 12, 31, [5, 6, 12, 13, 19, 20, 26, 27]),
    ],
)
def test_months_of_every_length(year: int, number: int, days: int, weekend: list[int]) -> None:
    table = sheet(month(year, number, [(LONG_NAME, {1: "4"})])).tables[0]
    _titles, numbers, student, _signature = table.rows
    assert len(cells(student)) == days + 3
    for row in (numbers, student):
        assert [i - 1 for i, grey in enumerate(is_grey(row)) if grey] == weekend
    widths = [int(width) for width in table._tbl.xpath("w:tblGrid/w:gridCol/@w:w")]
    assert len(widths) == days + 3
    in_centimetres = [round(width / 567, 2) for width in widths]
    assert 27.6 < sum(in_centimetres) < 27.8  # the page without its margins of one centimetre
    assert min(in_centimetres[2:-1]) >= 0.6  # a day has room for "6,5"
    assert in_centimetres[1] > 6.4  # and a name for some forty characters


def test_titles_are_repeated_and_the_signature_stays_with_the_last_students() -> None:
    data = month(2026, 12, [(f"Talaba {number}", {number % 31 + 1: "4"}) for number in range(300)])
    rows = list(sheet(data).tables[0].rows)
    assert len(rows) == 2 + 300 + 1
    repeated = [bool(row._tr.xpath("w:trPr/w:tblHeader")) for row in rows]
    assert repeated == [True, True, *[False] * 301]
    assert all(row._tr.xpath("w:trPr/w:cantSplit") for row in rows)
    kept = [bool(row._tr.xpath("w:tc[1]/w:p/w:pPr/w:keepNext")) for row in rows]
    assert kept == [*[False] * 300, True, True, False]
    assert cells(rows[301])[:2] == ["300", "Talaba 299"]


def test_signers() -> None:
    named = TabelSettings(
        director_title="Sinov akademiyasi direktori",
        director_name="A. A. Aliyev",
        responsible_title="O'quv bo'limi boshlig'i",
        responsible_name="B. B. Boboyeva",
    )
    document = sheet(DECEMBER, named)
    assert [p.text for p in document.paragraphs[1:3]] == ["Sinov akademiyasi direktori", "\t A. A. Aliyev"]
    assert cells(document.tables[0].rows[-1]) == ["O'quv bo'limi boshlig'i  B. B. Boboyeva"]
    unnamed = sheet(DECEMBER, TabelSettings(director_name=""))
    assert unnamed.paragraphs[2].text == "\t \t"  # two lines to write on


def test_control_characters_do_not_break_the_file() -> None:
    """Word puts a vertical tab on the clipboard for a line break; a non-breaking space may stay."""
    signers = TabelSettings(
        director_name="M.\u00a0K.\x0b Karimbekova", responsible_title="Mas'ul\uffff xodim"
    )
    document = sheet(month(2026, 12, [("Aliyev\x0b Vali\x00", {1: "4"})]), signers, "Yunusobod\x0b")
    assert cells(document.tables[0].rows[2])[1] == "Aliyev Vali"
    assert document.paragraphs[2].text == "\t M.\u00a0K. Karimbekova"
    assert document.paragraphs[7].text == "Tuman (shahar): Yunusobod"
    assert cells(document.tables[0].rows[-1])[0].startswith("Mas'ul xodim ")


@pytest.mark.parametrize("name", ["", "B. B. Boboyeva"])
def test_a_long_title_leaves_room_for_the_signature(name: str) -> None:
    """The line goes from one place of the page to another: behind a title that ends later there is none."""
    title = "Toshkent ta'lim akademiyasi o'quv bo'limi boshlig'i, davomat uchun mas'ul xodim"
    row = sheet(DECEMBER, TabelSettings(responsible_title=title, responsible_name=name)).tables[0].rows[-1]
    marks = [
        mark.tag
        for mark in row._tr.iter(qn("w:t"), qn("w:br"), qn("w:tab"))
        if mark.getparent().tag == qn("w:r")
    ]
    assert marks[:3] == [qn("w:t"), qn("w:br"), qn("w:tab")]
    short = sheet(DECEMBER, TabelSettings(responsible_name=name)).tables[0].rows[-1]
    assert not short._tr.xpath(".//w:br")


def test_districts_by_region() -> None:
    def district(number: int, name: str, region: str) -> NamedDistrict:
        return NamedDistrict(id=number, name=name, region=region)

    names: dict[int | None, NamedDistrict] = {
        1: district(1, "Yashnobod", "Toshkent shahri"),
        2: district(2, "Qibray", "Toshkent viloyati"),
        3: district(3, "Mirobod", "Toshkent shahri"),
        4: district(4, "Samarqand viloyati (tuman ko'rsatilmagan)", "Samarqand viloyati"),
    }
    assert district_line(names, []) == "barchasi"
    assert district_line(names, [1]) == "Yashnobod (Toshkent shahri)"
    assert (
        district_line(names, [1, 2, 3]) == "Yashnobod, Mirobod (Toshkent shahri); Qibray (Toshkent viloyati)"
    )
    assert district_line(names, [0, 4]) == "Samarqand viloyati (tuman ko'rsatilmagan); tumani tanilmaganlar"
