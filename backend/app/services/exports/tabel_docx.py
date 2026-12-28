"""The monthly attendance sheet as a Word document, ready to be signed (TZ 2.7, 4.10).

Landscape A4 with one column for every day of the month. The table is written as XML in one piece: cell by
cell through python-docx, three hundred students would take minutes.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import BinaryIO
from xml.sax.saxutils import escape

from docx import Document
from docx.document import Document as WordDocument
from docx.enum.section import WD_ORIENT
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.oxml.table import CT_Tbl
from docx.shared import Cm, Pt
from docx.text.paragraph import Paragraph

from app.core.clock import utc_now
from app.schemas.indicators import NamedDistrict
from app.services.app_settings import TabelSettings
from app.services.exports import texts as t
from app.services.exports.formats import NBSP, month, number, period
from app.services.metrics.filters import UNKNOWN
from app.services.metrics.tabel import TabelData, TabelRow

FONT = "Times New Roman"
WEEKEND = "D9D9D9"
MARGIN = 1.0  # centimetres, like all sizes below
PAGE_WIDTH, PAGE_HEIGHT = 29.7, 21.0
INNER = PAGE_WIDTH - 2 * MARGIN
NUMBER_WIDTH, DAY_WIDTH, TOTAL_WIDTH = 0.8, 0.62, 1.2  # the names get the rest
APPROVAL_LEFT = 17.5  # where the block of the director begins
SIGNATURE_END = 12  # where the line for the signature of the responsible person ends
LONG_TITLE = 40  # characters; a longer one would leave no room for the signature on the same line

# Paragraph styles of the table; the rest of the document uses the style "Normal".
CELL, NAME, HEAD = "Tabel", "TabelName", "TabelHead"


def write_tabel(
    data: TabelData,
    as_of: date | None,
    districts: str,
    signers: TabelSettings,
    organization: str,
    stream: BinaryIO,
) -> None:
    """`as_of`: up to which day the sheet is filled in while the month is not over; None afterwards."""
    organization, its_month = _visible(organization), month(data.year, data.month)
    document = Document()
    _set_up(document, organization, f"{t.TABEL}, {its_month}")
    _approval(document, signers)
    _heading(document, organization, its_month, as_of, _visible(districts))
    document.element.body.insert_element_before(_table(data), "w:sectPr")
    _signature(document.tables[0].rows[-1].cells[0].paragraphs[0], signers)
    # A document has to end with a paragraph; a small and hidden one opens no empty page behind a full one.
    end = document.add_paragraph()
    end.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    end.paragraph_format.line_spacing = Pt(1)
    end._p.get_or_add_pPr().append(parse_xml(f"<w:rPr {nsdecls('w')}><w:vanish/></w:rPr>"))
    document.save(stream)


def district_line(names: Mapping[int | None, NamedDistrict], ids: Collection[int]) -> str:
    """The chosen districts by region: "Yashnobod, Mirobod (Toshkent shahri); Qibray (Toshkent viloyati)".

    Whether a name is a district or a town is not known, so nothing is added to it.
    """
    regions: dict[str, list[str]] = {}
    for district in (names[i] for i in ids if i in names):
        # "Samarqand viloyati (tuman ko'rsatilmagan)" already says where it is.
        region = "" if district.name.startswith(district.region) else district.region
        regions.setdefault(region, []).append(district.name)
    parts = [", ".join(group) + (f" ({region})" if region else "") for region, group in regions.items()]
    if UNKNOWN in ids:
        parts.append(t.WITHOUT_DISTRICT)
    return "; ".join(parts) or t.ALL_DISTRICTS


# --------------------------------------------------------------------------------------- page and text around
def _set_up(document: WordDocument, organization: str, title: str) -> None:
    section = document.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width, section.page_height = Cm(PAGE_WIDTH), Cm(PAGE_HEIGHT)
    section.left_margin = section.right_margin = Cm(MARGIN)
    section.top_margin, section.bottom_margin = Cm(MARGIN), Cm(1.3)
    section.header_distance = section.footer_distance = Cm(0.6)

    # Word knows no Uzbek spelling and would underline every single name in red.
    defaults = document.styles.element.xpath("w:docDefaults/w:rPrDefault/w:rPr/w:lang")
    defaults[0].set(qn("w:val"), "uz-Latn-UZ")
    normal = document.styles["Normal"]
    normal.font.name, normal.font.size, normal.font.no_proof = FONT, Pt(12), True
    normal.paragraph_format.space_after, normal.paragraph_format.line_spacing = Pt(0), 1.0
    for name, size, is_bold, alignment in (
        (CELL, 9, False, WD_ALIGN_PARAGRAPH.CENTER),
        (NAME, 10, False, WD_ALIGN_PARAGRAPH.LEFT),
        (HEAD, 9, True, WD_ALIGN_PARAGRAPH.CENTER),
    ):
        style = document.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = normal
        style.font.size, style.font.bold = Pt(size), is_bold
        style.paragraph_format.alignment = alignment
    document.styles[NAME].paragraph_format.left_indent = Cm(0.1)

    properties = document.core_properties
    properties.title, properties.author, properties.comments = title, organization, ""
    properties.created = properties.modified = utc_now().replace(tzinfo=None)

    footer = section.footer.paragraphs[0]
    footer.style = normal  # the style of footers brings tab stops of a portrait page
    footer.paragraph_format.tab_stops.add_tab_stop(Cm(INNER), WD_TAB_ALIGNMENT.RIGHT)
    footer.add_run(f"{title}\t").font.size = Pt(8)
    for field in ("PAGE", "NUMPAGES"):
        if field == "NUMPAGES":
            footer.add_run(" / ").font.size = Pt(8)
        code = f'<w:fldSimple {nsdecls("w")} w:instr="{field}"><w:r><w:rPr><w:sz w:val="16"/></w:rPr>'
        footer._p.append(parse_xml(f"{code}<w:t>1</w:t></w:r></w:fldSimple>"))


def _approval(document: WordDocument, signers: TabelSettings) -> None:
    """Top right: who approves the sheet, with room for the signature and the date."""

    def line(text: str = "") -> Paragraph:
        paragraph = document.add_paragraph(text)
        paragraph.paragraph_format.left_indent = Cm(APPROVAL_LEFT)
        return paragraph

    line().add_run(t.APPROVED).bold = True
    line(signers.director_title)
    signature = line()
    signature.paragraph_format.space_before = Pt(6)
    _add_blank(signature, APPROVAL_LEFT + 4)
    signature.add_run(f" {signers.director_name}")
    if not signers.director_name:
        _add_blank(signature, INNER - 0.5)
    line(t.APPROVAL_DATE).paragraph_format.space_before = Pt(6)


def _heading(
    document: WordDocument, organization: str, its_month: str, as_of: date | None, districts: str
) -> None:
    lines = [
        (organization, 12, False),
        (t.TABEL.upper(), 14, True),
        (t.TABEL_MONTH.format(month=its_month), 12, True),
        (t.TABEL_DISTRICTS.format(names=districts), 12, False),
    ]
    if as_of:  # nobody should sign half a month for a whole one
        lines.insert(3, (t.TABEL_AS_OF.format(day=period(as_of, as_of)), 12, False))
    paragraphs = [document.add_paragraph() for _ in lines]
    for paragraph, (text, size, is_bold) in zip(paragraphs, lines, strict=True):
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(text)
        run.bold, run.font.size = is_bold, Pt(size)
    paragraphs[0].paragraph_format.space_before = Pt(8)
    paragraphs[-1].paragraph_format.space_after = Pt(6)


def _signature(paragraph: Paragraph, signers: TabelSettings) -> None:
    """The responsible person; without a name in the settings there is a line to write it by hand."""
    title = paragraph.add_run(f"{signers.responsible_title} ")
    if len(signers.responsible_title) > LONG_TITLE:
        title.add_break()
    paragraph.paragraph_format.space_before = Pt(18)
    _add_blank(paragraph, SIGNATURE_END)
    if signers.responsible_name:
        paragraph.add_run(f" {signers.responsible_name}")
        return
    paragraph.add_run(f" {t.SIGNATURE}  ").font.size = Pt(9)
    _add_blank(paragraph, 23)
    paragraph.add_run(f" {t.SIGNER_NAME}").font.size = Pt(9)


def _add_blank(paragraph: Paragraph, until: float) -> None:
    """A line to write on, up to this distance from the margin of the page."""
    paragraph.paragraph_format.tab_stops.add_tab_stop(Cm(until), WD_TAB_ALIGNMENT.LEFT, WD_TAB_LEADER.LINES)
    paragraph.add_run("\t")


# -------------------------------------------------------------------------------------------------- the table
def _twips(centimetres: float) -> int:
    """Tables are measured in twentieths of a point."""
    return round(centimetres * 1440 / 2.54)


def _table(data: TabelData) -> CT_Tbl:
    days = [day.day.day for day in data.days]
    weekend = [day.is_weekend for day in data.days]
    names = INNER - NUMBER_WIDTH - DAY_WIDTH * len(days) - TOTAL_WIDTH
    widths = [NUMBER_WIDTH, names, *[DAY_WIDTH] * len(days), TOTAL_WIDTH]
    grid = "".join(f'<w:gridCol w:w="{_twips(width)}"/>' for width in widths)
    last = len(data.rows) - 1
    rows = [
        _head_rows(days, weekend, names),
        *(
            _student(position, row, weekend, names, keep=position >= last - 1)
            for position, row in enumerate(data.rows)
        ),
        _signature_row(len(widths)),
    ]
    return parse_xml(
        f"<w:tbl {nsdecls('w')}>{_PROPERTIES}<w:tblGrid>{grid}</w:tblGrid>{''.join(rows)}</w:tbl>"
    )


_BORDERS = "".join(
    f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
    for side in ("top", "left", "bottom", "right", "insideH", "insideV")
)
_PROPERTIES = (
    f'<w:tblPr><w:tblW w:w="{_twips(INNER)}" w:type="dxa"/><w:tblInd w:w="0" w:type="dxa"/>'
    f'<w:tblBorders>{_BORDERS}</w:tblBorders><w:tblLayout w:type="fixed"/>'
    '<w:tblCellMar><w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar></w:tblPr>'
)


def _head_rows(days: Sequence[int], weekend: Sequence[bool], names: float) -> str:
    """Two lines that Word repeats on every page: titles and, under "days of the month", the numbers."""
    first = [
        _cell(t.ROW_NUMBER, NUMBER_WIDTH, HEAD, merge="restart"),
        _cell(t.FULL_NAME, names, HEAD, merge="restart"),
        _cell(t.DAYS_OF_MONTH, DAY_WIDTH * len(days), HEAD, span=len(days)),
        _cell(t.SHEET_TOTAL, TOTAL_WIDTH, HEAD, merge="restart"),
    ]
    second = [
        _cell("", NUMBER_WIDTH, HEAD, merge="continue"),
        _cell("", names, HEAD, merge="continue"),
        *(_cell(str(day), DAY_WIDTH, HEAD, is_grey=off) for day, off in zip(days, weekend, strict=True)),
        _cell("", TOTAL_WIDTH, HEAD, merge="continue"),
    ]
    return _row(first, is_header=True) + _row(second, is_header=True)


def _student(position: int, row: TabelRow, weekend: Sequence[bool], names: float, *, keep: bool) -> str:
    hours = zip(row.hours, weekend, strict=True)
    return _row(
        [
            _cell(str(position + 1), NUMBER_WIDTH, CELL, keep=keep),
            _cell(row.full_name, names, NAME, keep=keep),
            *(_cell(_hours(value), DAY_WIDTH, CELL, is_grey=off, keep=keep) for value, off in hours),
            _cell(_hours(row.total), TOTAL_WIDTH, HEAD, keep=keep),
        ]
    )


def _signature_row(columns: int) -> str:
    """The signature is a row without borders. As a paragraph below the table it could stand alone on the last
    page; now the last two students stay with it, see `keep`.
    """
    borders = "".join(f'<w:{side} w:val="nil"/>' for side in ("left", "bottom", "right"))
    properties = (
        f'<w:tcW w:w="{_twips(INNER)}" w:type="dxa"/><w:gridSpan w:val="{columns}"/>'
        f"<w:tcBorders>{borders}</w:tcBorders>"
    )
    return _row([f"<w:tc><w:tcPr>{properties}</w:tcPr><w:p/></w:tc>"])


def _hours(value: Decimal | None) -> str:
    """Empty: there was no lesson on this day; 0: the student was absent."""
    return "" if value is None else number(value, 2)


def _row(cells: Iterable[str], *, is_header: bool = False) -> str:
    header = "<w:tblHeader/>" if is_header else ""
    properties = f'<w:trPr><w:cantSplit/><w:trHeight w:val="255" w:hRule="atLeast"/>{header}</w:trPr>'
    return f"<w:tr>{properties}{''.join(cells)}</w:tr>"


def _cell(
    text: str,
    width: float,
    style: str,
    *,
    span: int = 1,
    merge: str = "",
    is_grey: bool = False,
    keep: bool = False,
) -> str:
    properties = [f'<w:tcW w:w="{_twips(width)}" w:type="dxa"/>']
    if span > 1:
        properties.append(f'<w:gridSpan w:val="{span}"/>')
    if merge:
        properties.append(f'<w:vMerge w:val="{merge}"/>')
    if is_grey:
        properties.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{WEEKEND}"/>')
    properties.append('<w:vAlign w:val="center"/>')
    keep_next = "<w:keepNext/>" if keep else ""
    small = '<w:rPr><w:sz w:val="14"/></w:rPr>' if style == CELL and len(text) > 4 else ""  # "12,75"
    run = f"<w:r>{small}<w:t>{escape(_visible(text))}</w:t></w:r>" if text else ""
    paragraph = f'<w:p><w:pPr><w:pStyle w:val="{style}"/>{keep_next}</w:pPr>{run}</w:p>'
    return f"<w:tc><w:tcPr>{''.join(properties)}</w:tcPr>{paragraph}</w:tc>"


def _visible(text: str) -> str:
    """Control characters, for example from an imported file, are not allowed in XML."""
    return "".join(char for char in text if char.isprintable() or char == NBSP)
