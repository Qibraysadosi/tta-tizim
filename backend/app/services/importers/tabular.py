"""Tables with a recognised header, whatever kind of file they come from.

The one module that importers need: it finds the header in untidy sheets (titles, empty rows, numbering, two
lines) and gives the rows below it. Columns with passport or personal ID numbers and birth dates are dropped
here, before anything else can read them.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from functools import partial
from itertools import islice, pairwise
from typing import Any

from app.core.clock import local_today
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
# Two columns that no file has: what the line nearest above a row and the sheet's name say about all its rows.
# A normalised title contains no "@".
ABOVE, SHEET_NAME = "@above", "@sheet"
_STATED_TITLES = {ABOVE: "Jadval ustidagi yozuv", SHEET_NAME: "Varaq nomi"}  # shown in the wizard

# Per wanted column: patterns that recognise its normalised header.
Hints = Sequence[Sequence[str]]

# Identity documents and birth dates are never read, not even for the preview (ARXITEKTURA.md, principle 7).
_PRIVATE = re.compile(
    r"pas+port|\bseriya|\bjsh|pinfl|shaxsiy (raqam|kod|identifik)|personal\w* (nomer|kod|identifik)"
    r"|tasdiqlovchi hujjat|lichnost|tugil|\brojd|\bbirth|\b(inn|stir|inps|id karta\w*|id card)\b"
    r"|\b(tug|d r|g r|t y|dob)\b"
)
# For columns with another title, the form of a passport number (two letters, 7 digits) and of a JShShIR:
# sex and century, birth date as ddmmyy, 7 digits.
_PERSONAL_NUMBER = re.compile(
    r"\b[a-z]{2} ?\d{7}\b|\b[1-6] ?(0[1-9]|[12]\d|3[01])(0[1-9]|1[0-2])(\d ?){8}\d\b"
)
# And the form of a date of birth. Nobody applied, learned or advertised that long ago, and "15.03.98" is read
# as 2098. A number is a year only below a title that says so: "Yili".
BIRTH_AGE = timedelta(days=15 * 365)
FIRST_BIRTH = 1930
_YEAR_TITLE = re.compile(r"\b(yil|god|year)")
_YEAR = re.compile(r"(19[3-9]|20[0-3])\d")
_TOTAL = re.compile(
    r"\W*(jami|umumiy|жами|умумий|итого|всего|total)(\s+(soni|сони|summa|сумма))?"
    r"\W*\d*\W*(ta|та|nafar|нафар)?\W*",
    re.IGNORECASE,
)
MAX_TOTAL = 40  # characters; also keeps the pattern from trying forever on a long text
_FULL_NAME = re.compile(r"\bf ?i ?(sh|o)\b")
_SAYS_NOTHING = re.compile(
    r"(?i)(лист|sheet|varaq|варақ|davomat\w*|давомат\w*|jadval|жадвал|guruh\w*|гуру[ҳх]\w*|групп\w*"
    r"|jami|жами|umumiy|умумий|итого|свод)?\d*|(\d\d?[./])?20\d\d([./]\d\d?)?|yil\w*|йил\w*"
)
_NAME_PARTS = ("Familiyasi", "Ismi", "Otasining ismi")
_DAY_MONTH = re.compile(r"\d{1,2}[./-](0[1-9]|1[0-2])")
_WEEKDAY = re.compile(
    r"dush\w*|sesh\w*|chor\w*|pay\w*|juma|shan\w*|yak\w*"
    r"|du|se|chr?|cho|pa?|ju?|sha?|yak?|[dsjy]|pn|vt|sr|cht|pt|sb|vs"
)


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
    stated: Mapping[str, str] = field(default_factory=dict)  # values of ABOVE and SHEET_NAME, if any
    in_title: str = ""  # pattern of a line above the rows that holds a value for all of them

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
            cells = (row[header.index] for row in self.peeked if -1 < header.index < len(row))
            different = dict.fromkeys(cell for cell in cells if cell is not None)
            result[header.key] = list(islice(different, limit))
        return result | {key: [value] for key, value in self.stated.items()}

    def rows(self) -> Iterator[tuple[int, Row]]:
        """Data rows with their numbers. Empty rows, repeated headers and totals are left out."""
        count = 0
        labels = {cell for row in self.header_rows for cell in row if _is_label(cell)}
        header = self.first_row - len(self.header_rows)
        for number, row in enumerate(self.sheet.open_rows(), start=self.sheet.first_row):
            if row not in self.header_rows and sum(cell in labels for cell in row if cell) > 1:
                if number < header or self.is_other_header(row, labels):
                    raise ImportFailed("second_table", sheet=self.name, row=max(header, number))
                continue  # the same header, with a word written in another way
            if number < self.first_row or not _is_data(row, self.header_rows):
                continue
            count += 1
            if count > MAX_ROWS:
                raise ImportFailed("too_many_rows", max=MAX_ROWS)
            yield number, row

    def is_other_header(self, row: Row, labels: Collection[Cell]) -> bool:
        """Below this header the columns mean something else: they stand in other places or for other days."""
        places = {place for header in self.header_rows for place in enumerate(header)}
        days = {header.index: header.value for header in self.headers if header.is_day}
        return any(
            (cell in labels and (index, cell) not in places) or days.get(index, cell) != cell
            for index, cell in enumerate(row)
            if cell is not None
        )

    def records(self, columns: Mapping[str, str]) -> Iterator[Record]:
        """Data rows as field values, for a mapping "field -> header key".

        Rows with nothing in the mapped columns are left out: many sheets are numbered far beyond the data.
        """
        index = {header.key: header.index for header in self.headers}
        places = [(name, index[key]) for name, key in columns.items() if index.get(key, -1) >= 0]
        stated = dict(self.stated)
        for number, row in self.rows():
            width = len(row)
            if self.in_title and _filled(row) == 1 and (value := stated_in(self.in_title, row)):
                stated[ABOVE] = value  # "2-guruh" in a line of its own between the students
                continue
            if stated and _filled(row) == 1:
                continue  # the signature of the teacher, not a student of the stated group
            values = {name: row[place] for name, place in places if place < width}
            if any(value is not None for value in values.values()):
                same = {name: stated[key] for name, key in columns.items() if key in stated}
                yield Record(number, values | same)


def _is_data(row: Row, header_rows: Sequence[Row]) -> bool:
    """False for empty rows, headers repeated on every page and totals ("Jami: 25 ta")."""
    if not row or row in header_rows:
        return False
    first = next(cell for cell in row if cell is not None)
    return not (isinstance(first, str) and len(first) <= MAX_TOTAL and _TOTAL.fullmatch(first))


def stated_in(pattern: str, cells: Iterable[Cell]) -> str | None:
    """The value that the last of these texts states: "MAS-01" in "Guruh: MAS-01"."""
    found = [match for cell in cells if isinstance(cell, str) and (match := re.search(pattern, cell))]
    return next((part for part in found[-1].groups() if part), "").strip(" -–.,") if found else None


def sheet_label(name: str) -> str | None:
    """The name of a sheet without its month: "MAS-01" for "MAS-01 dekabr", None for "Dekabr" or "Sheet1"."""
    words = [word for word in re.split(r"[\s()_,]+", name) if word and not _SAYS_NOTHING.fullmatch(word)]
    label = " ".join(word for word in words if parse_date(f"1 {word} 2000") is None)
    return label if any(map(str.isalnum, label)) and not label.isdecimal() else None


def read_tables(sheet: Sheet, hints: Hints = (), in_title: str = "") -> list[Table]:
    """The tables of a sheet: one, or with `in_title` all that stand below each other under other headers."""
    table = read_table(sheet, hints, in_title)
    if table is None:
        return []
    # Without a column per day another header cannot name other days, and long lists are not read twice.
    if not in_title or not any(header.is_day for header in table.headers):
        return [table]
    labels = {cell for row in table.header_rows for cell in row if _is_label(cell)}

    def is_header(row: Row) -> bool:
        return row in table.header_rows or sum(cell in labels for cell in row if cell) > 1

    if not any(is_header(row) and table.is_other_header(row, labels) for row in sheet.open_rows()):
        return [table]
    rows = list(sheet.open_rows())
    starts = [i for i, row in enumerate(rows) if is_header(row)]
    starts = [i for i in starts if i - 1 not in starts]  # the first line of a header
    cuts = [0, *(_title_above(rows, start) for start in starts[1:]), len(rows)]
    parts = [Sheet(sheet.name, partial(iter, rows[a:b]), first_row=a + 1) for a, b in pairwise(cuts)]
    return [found for part in parts if (found := read_table(part, hints, in_title))]


def _title_above(rows: Sequence[Row], start: int) -> int:
    """Where the titles of the table begin whose header stands at `start`: narrow lines right above it."""
    while start and _filled(rows[start - 1]) < 3:
        start -= 1
    return start


def read_table(sheet: Sheet, hints: Hints = (), in_title: str = "") -> Table | None:
    """Find the header of a sheet. None when nothing among its first rows looks like one."""
    rows = list(islice(sheet.open_rows(), PEEK_ROWS))
    head = _find_head(rows, hints)
    if head is None:
        return None
    above = (cell for row in rows[: head.start] for cell in row)
    header_rows = tuple(rows[head.start : head.end])
    peeked = tuple(row for row in rows[head.end :] if _is_data(row, header_rows))
    headers = [h for h in _headers(_name_parts(head.cells, peeked)) if not _is_private(peeked, h)]
    titles = tuple(cell[:MAX_TITLE] for cell in above if isinstance(cell, str))
    stated = {}
    if in_title:
        first = next((row for row in rows[head.end :] if _filled(row)), ())
        nearest = [*titles, *(first if _filled(first) == 1 else ())]
        found = {ABOVE: stated_in(in_title, nearest), SHEET_NAME: sheet_label(sheet.name)}
        stated = {key: value for key, value in found.items() if value}
        headers += [Header(key, _STATED_TITLES[key], -1, _STATED_TITLES[key]) for key in stated]
    return Table(
        sheet=sheet,
        headers=tuple(headers),
        titles=titles,
        first_row=sheet.first_row + head.end,
        header_rows=header_rows,
        peeked=peeked,
        stated=stated,
        in_title=in_title,
    )


def _name_parts(cells: Row, rows: Sequence[Row]) -> Row:
    """Titles for a name in three columns that has one title: "F.I.Sh." says itself what stands in them."""
    for start, title in enumerate(cells):
        if not (isinstance(title, str) and _FULL_NAME.search(normalize_text(title))):
            continue
        if not _have_words(rows, start, at_most=1):
            continue  # the whole name is there, so the column beside it is something else
        end = start + 1
        while end < start + 3 and (end >= len(cells) or cells[end] is None) and _have_words(rows, end, 2):
            end += 1
        if end > start + 1:
            return (*cells[:start], *_NAME_PARTS[: end - start], *cells[end:])
    return cells


def _have_words(rows: Sequence[Row], column: int, at_most: int) -> bool:
    """True when most rows have a word in the column, or as many as this."""
    cells = [row[column] for row in rows if column < len(row)]
    return sum(_is_label(cell) and len(as_text(cell).split()) <= at_most for cell in cells) * 2 > len(rows)


def _is_private(rows: Sequence[Row], header: Header) -> bool:
    """Do most cells hold numbers of identity documents, or most of them dates of birth?"""
    column = header.index
    cells = [row[column] for row in rows if column < len(row) and row[column] is not None]
    has_years = _YEAR_TITLE.search(header.key) is not None
    numbers = sum(_PERSONAL_NUMBER.search(normalize_text(as_text(cell))) is not None for cell in cells)
    births = sum(_is_birth(cell, has_years=has_years) for cell in cells)
    return max(numbers, births) * 2 > len(cells)


def _is_birth(cell: Cell, *, has_years: bool) -> bool:
    text, today = as_text(cell), local_today()
    if text.isdecimal():  # otherwise an amount such as 25 000 would be a day of 1968
        return has_years and _YEAR.fullmatch(text) is not None and int(text) < (today - BIRTH_AGE).year
    day = parse_date(cell) if isinstance(cell, str | date) else None
    # Nobody was born in 1026: that is a typing error in another day, and the column would vanish with it.
    return day is not None and day.year >= FIRST_BIRTH and abs(day - today) > BIRTH_AGE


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
    return isinstance(cell, str) and any(char.isalpha() or char in "№#" for char in cell)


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
    Lesson numbers and weekdays above the days are no groups; the days count.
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
        if label is None or label == title:
            has_ordinary = has_ordinary or title is not None
            cells.append(title)
            continue
        if title is not None and _is_above_day(title, label):
            has_groups = True
            cells.append(label)
            continue
        opens_group = upper[column + 1] is None and lower[column + 1] is not None
        if group is None or (title is not None and not opens_group):
            return None
        has_groups = True
        is_name_part = _FULL_NAME.search(normalize_text(as_text(group)))
        cells.append(f"{as_text(group)} {label}" if _is_label(label) and not is_name_part else label)
    return tuple(cells) if has_ordinary and has_groups else None


def _is_above_day(title: Cell, label: Cell) -> bool:
    """A lesson number above a date, or a weekday above a date or a day of the month.

    A number below a number is no date: it may be the hours of that day.
    """
    if as_text(title).isdecimal():
        text = as_text(label)
        return isinstance(label, date) or bool(_DAY_MONTH.fullmatch(text)) or parse_date(text) is not None
    return _is_value(label) and _WEEKDAY.fullmatch(normalize_text(as_text(title))) is not None


def _is_numbering(row: Row) -> bool:
    """A row that only numbers the columns: 1 | 2 | 3 … or А | Б | 1 | 2 …"""
    texts = [as_text(cell) for cell in row if cell is not None]
    numbers = [int(text) for text in texts if text.isdecimal() and len(text) <= 3]
    others = [text for text in texts if not text.isdecimal()]
    is_count = len(numbers) > 1 and numbers == list(range(1, len(numbers) + 1))
    return is_count and all(len(text) == 1 for text in others)
