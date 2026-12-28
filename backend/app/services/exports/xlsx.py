"""Building blocks of the Excel files: columns, cells and the page setup for printing."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from functools import cache
from typing import BinaryIO

from openpyxl import Workbook
from openpyxl.cell import Cell, WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Border, Font, NamedStyle, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.page import PageMargins
from openpyxl.worksheet.properties import PageSetupProperties
from openpyxl.worksheet.worksheet import Worksheet

from app.services.exports import look
from app.services.exports import texts as t
from app.services.exports.formats import currency_sign

Value = int | float | Decimal | date | str | None

# Excel puts in the separators of the reader's own country: "1 234,5" with Uzbek or Russian settings.
TEXT = "@"
COUNT = "#,##0"
SHARE = "0.0%"
GROWTH = "+0.0%;-0.0%;0.0%"
POINTS = f'+0.0" {t.POINTS}";-0.0" {t.POINTS}";0.0" {t.POINTS}"'
DURATION = "[h]:mm"
MINUTES_PER_DAY = 24 * 60
DAY = "dd.mm.yyyy"
MOMENT = "dd.mm.yyyy hh:mm"

FONT = "Calibri"
LINE = 15.0  # height of a line of text, in points
# What XML does not allow: openpyxl knows the control characters, but not the last two.
_NOT_IN_XML = re.compile(f"{ILLEGAL_CHARACTERS_RE.pattern}|[\ufffe\uffff]")
HAIRLINE = Border(bottom=Side(style="thin", color=look.RULE))


def money_format(currency: str) -> str:
    """The sign is a part of the format, so the cell stays a number."""
    digits = "#,##0" if currency == "UZS" else "#,##0.00"
    return f'{digits}" {currency_sign(currency)}"' if currency else digits


@dataclass(frozen=True, slots=True)
class Column:
    title: str
    width: float
    format: str = COUNT
    group: str = ""  # common title above neighbouring columns


class Emphasis(Enum):
    """(bold, colour of the text, colour of the row)"""

    PLAIN = (False, look.INK, None)
    QUIET = (False, look.INK_2, look.SUNKEN)  # days off
    TOTAL = (True, look.INK, look.ACCENT_SOFT)
    SECTION = (True, look.ACCENT, look.SUNKEN)
    HEADER = (True, look.ON_ACCENT, look.ACCENT)


@dataclass(frozen=True, slots=True)
class Look:
    font: Font
    fill: PatternFill
    alignment: Alignment
    number_format: str


@cache
def look_of(number_format: str, emphasis: Emphasis = Emphasis.PLAIN, color: str | None = None) -> Look:
    """Kept for the next cell: building these objects anew for every cell would take most of the time."""
    bold, text_color, background = emphasis.value
    is_text = number_format in (TEXT, DAY, MOMENT)
    return Look(
        font=Font(name=FONT, size=11, bold=bold, color=color or text_color),
        fill=PatternFill("solid", fgColor=background) if background else PatternFill(),
        alignment=Alignment(
            horizontal="left" if is_text else "right", vertical="center", wrap_text=is_text, indent=1
        ),
        number_format=number_format,
    )


def put(cell: Cell, value: Value) -> None:
    """Write a value; None becomes a dash, "" leaves the cell empty.

    Text stays text, however it begins: names come from other people, and "=HYPERLINK(…)" in place of a name
    must not become a formula (TZ 4.12). The number format "@" of all texts keeps it so even when somebody
    edits the cell. Control characters from an imported file would make the workbook unreadable.
    """
    if value is None:
        value = t.DASH
    if isinstance(value, str):
        value = _NOT_IN_XML.sub("", value) or None
    cell.value = value
    if value and isinstance(value, str):
        cell.data_type = "s"


def fill(cell: Cell, value: Value, number_format: str = TEXT, emphasis: Emphasis = Emphasis.PLAIN) -> None:
    if number_format == DURATION and isinstance(value, float):
        # The format cuts the seconds off; the panel and the PDF round them.
        value = int(value * MINUTES_PER_DAY + 0.5) / MINUTES_PER_DAY
    put(cell, value)
    its_look = look_of(number_format, emphasis)
    cell.font, cell.fill, cell.border = its_look.font, its_look.fill, HAIRLINE
    cell.alignment, cell.number_format = its_look.alignment, its_look.number_format


def named_style(
    book: Workbook, name: str, emphasis: Emphasis, color: str | None = None, number_format: str = TEXT
) -> str:
    """A look under a name of its own: the fastest way to give it to many thousands of cells."""
    its_look = look_of(number_format, emphasis, color)
    style = NamedStyle(
        name,
        font=its_look.font,
        fill=its_look.fill,
        border=HAIRLINE,
        alignment=its_look.alignment,
        number_format=its_look.number_format,
    )
    book.add_named_style(style)
    return name


def name_width(names: Iterable[str]) -> float:
    """As wide as the longest name, within reason: a longer one goes on in a second line."""
    return min(max(map(len, names), default=0) * 1.1 + 4, 48)


def new_book(title: str, author: str, *, write_only: bool = False) -> Workbook:
    book = Workbook(write_only=write_only)
    if not write_only:
        book.remove(book.worksheets[0])
    book.properties.title = title
    book.properties.creator = _NOT_IN_XML.sub("", author)
    return book


def prepare_print(sheet: Worksheet, title: str, *, landscape: bool = True) -> None:
    """A4, all columns on one page."""
    sheet.page_setup.orientation = "landscape" if landscape else "portrait"
    sheet.page_setup.paperSize = 9  # A4
    sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
    sheet.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    sheet.page_margins = PageMargins(left=0.4, right=0.4, top=0.7, bottom=0.6, header=0.3, footer=0.3)
    assert sheet.oddHeader is not None
    assert sheet.oddFooter is not None
    sheet.oddHeader.left.text = title.replace("&", "&&")
    sheet.oddFooter.right.text = "&P / &N"


def write_long_table(
    stream: BinaryIO,
    sheet_name: str,
    title: str,
    author: str,
    columns: Sequence[Column],
    rows: Iterable[Sequence[Value]],
    colors: Mapping[tuple[str, str], str] | None = None,
) -> None:
    """A workbook with one table. The rows go to the file one by one, because there can be tens of thousands.

    `colors`: (title of a column, text) and the colour that this text has there.
    """
    book = new_book(title, author, write_only=True)
    sheet: Worksheet = book.create_sheet(sheet_name)
    for position, column in enumerate(columns, start=1):
        sheet.column_dimensions[get_column_letter(position)].width = column.width
    sheet.freeze_panes = "B2"
    sheet.print_title_rows = "1:1"
    prepare_print(sheet, title)

    # Titles begin at the left, those of figures, too: at the right end Excel puts the buttons of the filter.
    header = named_style(book, "tta-header", Emphasis.HEADER)
    plain = {
        number_format: named_style(book, f"tta-plain-{i}", Emphasis.PLAIN, number_format=number_format)
        for i, number_format in enumerate(dict.fromkeys(column.format for column in columns))
    }
    colored: dict[tuple[str, Value], str] = {
        place: named_style(book, f"tta-color-{i}", Emphasis.PLAIN, color)
        for i, (place, color) in enumerate((colors or {}).items())
    }

    def styled(value: Value, style: str) -> Cell:
        cell = WriteOnlyCell(sheet)
        cell.style = style
        put(cell, value)
        return cell

    sheet.append([styled(column.title, header) for column in columns])
    count = 0
    for row in rows:
        cells = zip(columns, row, strict=True)
        sheet.append(
            [
                styled(value, colored.get((column.title, value), plain[column.format]))
                for column, value in cells
            ]
        )
        count += 1
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(columns))}{count + 1}"
    book.save(stream)


class SheetWriter:
    """A sheet that is written from top to bottom."""

    def __init__(self, book: Workbook, title: str) -> None:
        self.sheet: Worksheet = book.create_sheet(title)
        self.sheet.sheet_view.showGridLines = False
        self.row = 1  # the next free one
        self.titles = 1  # where the titles of the latest table begin
        self.body = 1  # the first row below them

    def cell(self, column: int) -> Cell:
        """A cell of the current row."""
        cell = self.sheet.cell(self.row, column)
        assert isinstance(cell, Cell)
        return cell

    def text(self, text: str, *, size: float = 11, bold: bool = False, color: str = look.INK_2) -> None:
        """A line that runs over the empty cells to the right."""
        cell = self.cell(1)
        fill(cell, text)
        cell.font = Font(name=FONT, size=size, bold=bold, color=color)
        cell.alignment = Alignment(vertical="center")
        cell.border = Border()
        self.sheet.row_dimensions[self.row].height = size * LINE / 11
        self.row += 1

    def paragraph(self, text: str, columns: Sequence[Column]) -> None:
        """A long text that goes on in the next lines, as wide as the table."""
        height = _lines(text, sum(column.width for column in columns)) * LINE
        self.text(text)
        row = self.row - 1
        self.sheet.merge_cells(start_row=row, end_row=row, start_column=1, end_column=len(columns))
        self.sheet.cell(row, 1).alignment = Alignment(vertical="top", wrap_text=True)
        self.sheet.row_dimensions[row].height = height

    def notes(self, *notes: str) -> None:
        self.row += 1
        for note in notes:
            self.text(note, size=10, color=look.INK_3)

    def header(self, columns: Sequence[Column]) -> None:
        """Titles of the columns; titles common to several of them stand in a line above."""
        self.titles = self.row
        if any(column.group for column in columns):
            self._common_titles(columns)
        lines = max(_lines(column.title, column.width) for column in columns)
        self.sheet.row_dimensions[self.row].height = lines * LINE + 4
        for position, column in enumerate(columns, start=1):
            title = self.cell(position)
            fill(title, column.title, TEXT, Emphasis.HEADER)
            if column.format not in (TEXT, DAY):
                title.alignment = Alignment(horizontal="right", vertical="center", wrap_text=True, indent=1)
        self.row += 1
        self.body = self.row

    def _common_titles(self, columns: Sequence[Column]) -> None:
        start = 0
        while start < len(columns):
            group, end = columns[start].group, start + 1
            while group and end < len(columns) and columns[end].group == group:
                end += 1
            for position in range(start, end):
                fill(self.cell(position + 1), "", TEXT, Emphasis.HEADER)
            if group:
                title = self.cell(start + 1)
                fill(title, group, TEXT, Emphasis.HEADER)
                title.alignment = Alignment(horizontal="center", vertical="center")
                self.sheet.merge_cells(
                    start_row=self.row, end_row=self.row, start_column=start + 1, end_column=end
                )
            start = end
        self.row += 1

    def line(
        self, columns: Sequence[Column], values: Iterable[Value], emphasis: Emphasis = Emphasis.PLAIN
    ) -> None:
        for position, (column, value) in enumerate(zip(columns, values, strict=True), start=1):
            fill(self.cell(position), value, column.format, emphasis)
        self.row += 1

    def section(self, columns: Sequence[Column], title: str) -> None:
        self.line(columns, [title, *[""] * (len(columns) - 1)], Emphasis.SECTION)

    def set_widths(self, columns: Sequence[Column]) -> None:
        for position, column in enumerate(columns, start=1):
            self.sheet.column_dimensions[get_column_letter(position)].width = column.width

    def freeze_titles(self) -> None:
        """The titles and the first column stay in sight; on paper the titles stand on every page."""
        self.sheet.freeze_panes = f"B{self.body}"
        self.repeat_titles()

    def repeat_titles(self) -> None:
        """The titles of the latest table stand on every page that follows them on paper."""
        self.sheet.print_title_rows = f"{self.titles}:{self.body - 1}"

    def add_filter(self, columns: Sequence[Column], rows: int) -> None:
        """Buttons for sorting and filtering this many rows, but not the line of totals below them."""
        last_cell = f"{get_column_letter(len(columns))}{self.body - 1 + rows}"
        self.sheet.auto_filter.ref = f"A{self.body - 1}:{last_cell}"


def _lines(text: str, width: float) -> int:
    """How many lines a text takes in a column of this width; words are not divided."""
    lines = 0
    for part in text.splitlines():
        lines, used = lines + 1, 0
        for word in part.split():
            if used and used + len(word) > width - 3:
                lines, used = lines + 1, 0
            used += len(word) + 1
    return max(lines, 1)
