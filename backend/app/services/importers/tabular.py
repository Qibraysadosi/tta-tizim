"""Tables with a recognised header, whatever kind of file they come from.

The one module that importers need: it finds the header in untidy sheets (titles, empty rows, numbering, two
lines) and gives the rows below it. Columns with passport or personal ID numbers and birth dates are dropped
here, before anything else can read them.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from itertools import islice, pairwise
from typing import Any

from app.services.importers.base import ImportFailed
from app.services.importers.cells import Cell, Row, as_text, names_a_day, parse_date, parse_number
from app.services.importers.files import Sheet, open_sheets
from app.services.normalize import normalize_text

__all__ = [
    "Cell",
    "Header",
    "Record",
    "Row",
    "Sheet",
    "Table",
    "as_text",
    "open_sheets",
    "parse_date",
    "parse_number",
    "read_table",
]

MAX_ROWS = 200_000
PEEK_ROWS = 60  # the header is searched here; the data rows among them serve as samples
MAX_TITLE = 200

# Per wanted column: patterns that recognise its normalised header.
Hints = Sequence[Sequence[str]]

# Identity documents and birth dates are never read, not even for the preview (ARXITEKTURA.md, principle 7).
_PRIVATE = re.compile(
    r"pas+port|\bseriya|\bjsh|pinfl|shaxsiy (raqam|kod|identifik)|personal\w* (nomer|kod|identifik)"
    r"|tasdiqlovchi hujjat|lichnost|tugil|\brojd|\bbirth|\b(inn|stir|inps|id karta\w*|id card)\b"
)
# The form of a JShShIR, for a column with another title: sex and century, birth date as ddmmyy, 7 digits.
_PERSONAL_NUMBER = re.compile(r"[1-6](0[1-9]|[12]\d|3[01])(0[1-9]|1[0-2])\d{9}")
_TOTAL = re.compile(
    r"\W*(jami|umumiy|жами|умумий|итого|всего|total)(\s+(soni|сони|summa|сумма))?"
    r"\W*\d*\W*(ta|та|nafar|нафар)?\W*",
    re.IGNORECASE,
)
MAX_TOTAL = 40  # characters; also keeps the pattern from trying forever on a long text


@dataclass(frozen=True, slots=True)
class Header:
    """One named column."""

    key: str  # normalised title, unique within the sheet: the second "Telefon" is "telefon#2"
    title: str  # as written in the file
    index: int
    value: Cell  # the header cell itself: a date or a number when the column stands for a day

    @property
    def is_day(self) -> bool:
        """True for a column that stands for a day ("1", "01.12", "1-dekabr", a date cell)."""
        return (
            not isinstance(self.value, str) or parse_date(self.value) is not None or names_a_day(self.title)
        )


@dataclass(frozen=True, slots=True)
class Record:
    """One data row reduced to the mapped fields."""

    row: int  # row number as shown in Excel
    values: dict[str, Cell]

    def get(self, name: str) -> Cell:
        """The cell, or None when it is empty or the field has no column in this file."""
        return self.values.get(name)

    def text(self, name: str) -> str:
        return as_text(self.values.get(name))


@dataclass(frozen=True, slots=True)
class Table:
    """A sheet whose header has been found."""

    sheet: Sheet
    headers: tuple[Header, ...]
    titles: tuple[str, ...]  # texts above the header
    first_row: int  # number of the first row after the header
    header_rows: tuple[Row, ...] = field(repr=False)
    peeked: tuple[Row, ...] = field(repr=False)

    @property
    def name(self) -> str:
        return self.sheet.name

    @property
    def keys(self) -> frozenset[str]:
        return frozenset(header.key for header in self.headers)

    def samples(self, limit: int = 20) -> dict[str, list[Cell]]:
        """Header key -> the first different values below it."""
        result: dict[str, list[Cell]] = {}
        for header in self.headers:
            cells = (row[header.index] for row in self.peeked if header.index < len(row))
            different = dict.fromkeys(cell for cell in cells if cell is not None)
            result[header.key] = list(islice(different, limit))
        return result

    def rows(self) -> Iterator[tuple[int, Row]]:
        """Data rows with their numbers. Empty rows, repeated headers and totals are left out."""
        count = 0
        for number, row in enumerate(self.sheet.open_rows(), start=1):
            if number < self.first_row or not _is_data(row, self.header_rows):
                continue
            count += 1
            if count > MAX_ROWS:
                raise ImportFailed("too_many_rows", max=MAX_ROWS)
            yield number, row

    def records(self, columns: Mapping[str, str]) -> Iterator[Record]:
        """Data rows as field values, for a mapping "field -> header key".

        Rows with nothing in the mapped columns are left out: many sheets are numbered far beyond the data.
        """
        index = {header.key: header.index for header in self.headers}
        places = [(name, index[key]) for name, key in columns.items() if key in index]
        for number, row in self.rows():
            width = len(row)
            values = {name: row[place] for name, place in places if place < width}
            if any(value is not None for value in values.values()):
                yield Record(number, values)


def _is_data(row: Row, header_rows: Sequence[Row]) -> bool:
    """False for empty rows, headers repeated on every page and totals ("Jami: 25 ta")."""
    if not row or row in header_rows:
        return False
    first = next(cell for cell in row if cell is not None)
    return not (isinstance(first, str) and len(first) <= MAX_TOTAL and _TOTAL.fullmatch(first))


def read_table(sheet: Sheet, hints: Hints = ()) -> Table | None:
    """Find the header of a sheet. None when nothing among its first rows looks like one."""
    rows = list(islice(sheet.open_rows(), PEEK_ROWS))
    head = _find_head(rows, hints)
    if head is None:
        return None
    above = (cell for row in rows[: head.start] for cell in row)
    header_rows = tuple(rows[head.start : head.end])
    peeked = tuple(row for row in rows[head.end :] if _is_data(row, header_rows))
    return Table(
        sheet=sheet,
        headers=tuple(h for h in _headers(head.cells) if not _holds_personal_numbers(peeked, h.index)),
        titles=tuple(cell[:MAX_TITLE] for cell in above if isinstance(cell, str)),
        first_row=head.end + 1,
        header_rows=header_rows,
        peeked=peeked,
    )


def _holds_personal_numbers(rows: Sequence[Row], column: int) -> bool:
    cells = [as_text(row[column]) for row in rows if column < len(row) and row[column] is not None]
    return sum(_PERSONAL_NUMBER.fullmatch(cell) is not None for cell in cells) * 2 > len(cells)


def _headers(cells: Row) -> tuple[Header, ...]:
    headers = []
    seen: Counter[str] = Counter()
    for index, value in enumerate(cells):
        title = " ".join(as_text(value).split())[:MAX_TITLE]
        key = normalize_text(title) or title.lower()
        if not title or _PRIVATE.search(key):
            continue
        seen[key] += 1
        unique = key if seen[key] == 1 else f"{key}#{seen[key]}"
        headers.append(Header(unique, title, index, value))
    return tuple(headers)


@dataclass(frozen=True, slots=True)
class _Head:
    """A row that may be the header, and how much speaks for it."""

    start: int  # position of its first line
    end: int  # position of the first line below it
    cells: Row  # one label per column
    known: int  # how many of the wanted columns it names
    stands_out: bool  # words above a column of numbers, dates or phones: data rows are not like that

    @property
    def labels(self) -> int:
        return len({cell for cell in self.cells if _is_label(cell)})


def _find_head(rows: Sequence[Row], hints: Hints) -> _Head | None:
    """The row that names the most wanted columns; if none names two, the wide row with the most labels.

    Titles are narrow and data rows look like the rows below them, so neither is mistaken for the header.
    """
    heads = [_as_head(rows, start, hints) for start, row in enumerate(rows) if any(map(_is_label, row))]
    distinct = [head for head in heads if head.stands_out]
    width = max(map(len, rows), default=0)
    if not distinct and any(_is_value_column(rows, column) for column in range(width)):
        return None  # a table without a header: every row resembles the next one
    heads = distinct or heads
    best = max(heads, key=lambda head: head.known, default=None)
    if best is None or best.known < 2:
        widest = max(map(_filled, rows), default=0)
        wide = [head for head in heads if _filled(head.cells) > max(1, widest / 2)]
        # In a table of words only, a data row may have as many labels as the header: the first one wins.
        best = max(wide, key=lambda head: head.labels if head.stands_out else 0, default=None)
    if best and best.end < len(rows) and _is_numbering(rows[best.end]):
        best = replace(best, end=best.end + 1)
    return best


def _as_head(rows: Sequence[Row], start: int, hints: Hints) -> _Head:
    end = start + 1
    cells = rows[start]
    if end < len(rows) and (combined := _two_lines(cells, rows[end])):
        cells, end = combined, end + 1
    return _Head(start, end, cells, _known_columns(cells, hints), _stands_out(cells, rows[end : end + 12]))


def _is_label(cell: Cell) -> bool:
    return isinstance(cell, str) and any(char.isalpha() for char in cell)


def _is_value(cell: Cell) -> bool:
    """A number, a date or a phone, whether typed as text or not."""
    return not _is_label(cell) and any(char.isdigit() for char in as_text(cell))


def _filled(row: Row) -> int:
    return sum(cell is not None for cell in row)


def _known_columns(cells: Row, hints: Hints) -> int:
    """Number of wanted columns named by these cells; one long title that mentions them all counts once."""
    keys = [normalize_text(cell[:MAX_TITLE]) for cell in cells if isinstance(cell, str)]
    named = [{index for index, key in enumerate(keys) if _matches(patterns, key)} for patterns in hints]
    return min(sum(map(bool, named)), len(set().union(*named)))


def _matches(patterns: Sequence[str], key: str) -> bool:
    return any(re.search(pattern, key) for pattern in patterns)


def _is_value_column(rows: Sequence[Row], column: int) -> bool:
    """True when most cells of the column are numbers, dates or phones."""
    cells = [row[column] for row in rows if column < len(row) and row[column] is not None]
    return sum(map(_is_value, cells)) * 2 > len(cells)


def _stands_out(cells: Row, below: Sequence[Row]) -> bool:
    above_values = any(_is_label(cell) and _is_value_column(below, i) for i, cell in enumerate(cells))
    above_hours = any(_is_day_above_hours(cell, below, i) for i, cell in enumerate(cells))
    return above_values or above_hours or _is_day_run(cells)


def _is_day_above_hours(cell: Cell, below: Sequence[Row], column: int) -> bool:
    """A whole date above anything but dates: an attendance sheet at the beginning of the month."""
    cells = [row[column] for row in below if column < len(row) and row[column] is not None]
    is_day = isinstance(cell, str | date) and parse_date(cell) is not None
    return is_day and bool(cells) and not any(map(parse_date, cells))


def _is_day_run(cells: Row) -> bool:
    """The days of an attendance sheet in rising order: 1 | 2 | 4 … or 01.12.2026 | 02.12.2026 …"""
    values = [cell for cell in cells if _is_value(cell)]
    dates = [parse_date(value) for value in values]
    numbers = [int(text) for text in map(as_text, values) if text.isdecimal() and len(text) <= 2]
    run: Sequence[Any] = dates if all(dates) else numbers
    return len(run) > 2 and len(run) == len(values) and all(a < b for a, b in pairwise(run))


def _two_lines(top: Row, below: Row) -> Row | None:
    """Labels of a header that takes two lines: groups ("Sanalar", "Kunlar") above, names or days below.

    The first line has a gap to the right of each group title and the second line is filled only under the
    groups. One ordinary column must stand beside them, otherwise the first line is a title of the table.
    """
    width = max(len(top), len(below))
    upper = [*top, *[None] * (width - len(top)), "end"]
    lower = [*below, *[None] * (width - len(below)), None]
    cells: list[Cell] = []
    group: Cell = None
    has_ordinary = has_groups = False
    for column in range(width):
        title, label = upper[column], lower[column]
        if title is not None:
            group = title
        if label is None:
            has_ordinary = has_ordinary or title is not None
            cells.append(title)
            continue
        opens_group = upper[column + 1] is None and lower[column + 1] is not None
        if group is None or (title is not None and not opens_group):
            return None
        has_groups = True
        cells.append(f"{as_text(group)} {label}" if _is_label(label) else label)
    return tuple(cells) if has_ordinary and has_groups else None


def _is_numbering(row: Row) -> bool:
    """A row that only numbers the columns: 1 | 2 | 3 … or А | Б | 1 | 2 …"""
    texts = [as_text(cell) for cell in row if cell is not None]
    numbers = [int(text) for text in texts if text.isdecimal() and len(text) <= 3]
    others = [text for text in texts if not text.isdecimal()]
    is_count = len(numbers) > 1 and numbers == list(range(1, len(numbers) + 1))
    return is_count and all(len(text) == 1 for text in others)
