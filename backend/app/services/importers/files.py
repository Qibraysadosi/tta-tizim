"""Opens uploaded XLSX and CSV files as sheets of plain rows, or says why it cannot.

Rows are streamed, so a sheet is never held in memory as a whole. Formulas are never evaluated: only the
results saved in the file are read. Hidden columns and sheets are left out, nobody is supposed to see them.
"""

from __future__ import annotations

import codecs
import csv
import io
import mmap
import re
from collections import Counter
from collections.abc import Callable, Collection, Iterator, Mapping
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from functools import partial
from itertools import repeat
from pathlib import Path
from typing import Any, BinaryIO, TextIO
from xml.etree import ElementTree
from zipfile import ZipFile

from defusedxml.ElementTree import iterparse as careful_iterparse  # type: ignore[import-untyped]
from openpyxl.reader.excel import ExcelReader
from openpyxl.styles.stylesheet import apply_stylesheet
from openpyxl.utils.cell import column_index_from_string
from openpyxl.worksheet._reader import (
    COL_TAG,
    DATA_TAG,
    INLINE_STRING,
    ROW_TAG,
    VALUE_TAG,
    WorkSheetParser,
)
from openpyxl.xml.constants import SHEET_MAIN_NS

from app.services.importers.base import ImportFailed
from app.services.importers.cells import Row, plain_row

MB = 1024 * 1024

# Guards against files that are small on disk and huge in memory. A real sheet of 200 000 rows unpacks to
# about 150 MB and shrinks 10-50 times when packed.
MAX_UNPACKED = 500 * MB
MAX_SHARED_STRINGS = 150 * MB  # the only part of a workbook that is loaded as a whole
MAX_PACK_RATIO = 200
SMALL_ENOUGH = 20 * MB  # below this size a high ratio is harmless
EXCEL_ROWS = 1_048_576
MAX_COLUMNS = 512
# A sheet may claim a million rows in a few bytes, and counting them takes a second. Without a limit a file of
# 8 MB could keep the import busy for hours.
MAX_SHEETS = 200
MAX_LINE = 4 * MB  # characters of a CSV line; a longer one is no table and would be loaded as a whole

HEAD_BYTES = 64 * 1024

_ZIP = b"PK\x03\x04"
_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # container of old .xls files and of encrypted .xlsx files
_ENCRYPTED = "EncryptedPackage".encode("utf-16-le")
_UTF16 = (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)
_MAIN = f"{{{SHEET_MAIN_NS}}}"
_INLINE_TEXTS = f"{_MAIN}t", f"{_MAIN}r/{_MAIN}t"  # plain, then formatted; not the hints how to pronounce it
_MERGED = re.compile(rb'mergeCell [^>]*ref="([A-Z]+)(\d+):[A-Z]+(\d+)"')
# With a document type a small file can unfold into gigabytes ("billion laughs") or read other files.
_DOCTYPE = re.compile(rb"<!DOCTYPE|\0")  # and a zero byte means another encoding, where it looks different
_BINARY = re.compile(rb"[\x00-\x08\x0e-\x1f]")
_DELIMITERS = ",;\t"
# The old Windows encoding has no қ, ғ, ҳ: Excel writes "?" for them, and "Қодиров" is lost for good.
_LOST_LETTER = re.compile(r"(?i)[а-яё]\?|\?[а-яё]")
MAX_LOST = 5  # a question mark may also be typed on purpose


@dataclass(frozen=True, slots=True)
class Sheet:
    """A visible worksheet, or a whole CSV file. Every call of `open_rows` reads from the top again."""

    name: str
    open_rows: Callable[[], Iterator[Row]]
    first_row: int = 1  # number of the first one of these rows in the file


@contextmanager
def open_sheets(path: Path) -> Iterator[list[Sheet]]:
    """The sheets of an XLSX or CSV file. The type is judged by content, never by the file name."""
    with path.open("rb") as source:
        head = source.read(HEAD_BYTES)
        if head.startswith(_ZIP):
            _check_archive(source)
            yield _workbook_sheets(source)
            return
    _check_text(path, head)
    yield [_csv_sheet(path, head)]


def _check_archive(source: BinaryIO) -> None:
    """Refuse archives that are no workbook or would unpack to an absurd size (a "zip bomb").

    The sizes are taken from the archive's own directory. That is safe: `zipfile` never returns more data
    than declared there.
    """
    with _broken_file(), ZipFile(source) as archive:
        entries = archive.infolist()
    names = {entry.filename for entry in entries}
    if "content.xml" in names:  # OpenDocument, the format of LibreOffice
        raise ImportFailed("file_not_xlsx")
    if not any(name.startswith("xl/") for name in names):
        raise ImportFailed("file_not_table")
    unpacked = sum(entry.file_size for entry in entries)
    packed = sum(entry.compress_size for entry in entries)
    strings = sum(e.file_size for e in entries if e.filename.lower().endswith("sharedstrings.xml"))
    is_bomb = unpacked > SMALL_ENOUGH and unpacked > packed * MAX_PACK_RATIO
    if is_bomb or unpacked > MAX_UNPACKED or strings > MAX_SHARED_STRINGS:
        raise ImportFailed("file_unpacks_too_large")


@contextmanager
def _broken_file() -> Iterator[None]:
    """Whatever a parser raises on a damaged file means the same to the user: the file cannot be read."""
    try:
        yield
    except ImportFailed:
        raise
    except Exception as error:
        raise ImportFailed("file_broken") from error


class _SheetParser(WorkSheetParser):
    """Reads a cell as (column, value), which is all we need.

    openpyxl describes every cell in full. Texts and numbers, nearly all cells of a table, are read here
    several times faster; dates, true and false, errors and cells without an address are left to openpyxl.
    """

    def parse_cell(self, element: Any) -> Any:
        kind, address = element.get("t", "n"), element.get("r")
        is_text = kind in ("s", "inlineStr")
        is_number = kind == "n" and int(element.get("s", 0)) not in self.date_formats
        if not address or not (is_text or is_number):
            cell: Any = super().parse_cell(element)
            return cell["column"], cell["value"]
        self.col_counter = column_index_from_string(address.rstrip("0123456789"))
        value: Any = None
        if kind == "inlineStr":
            inline = element.find(INLINE_STRING)
            if inline is not None:
                value = "".join(text.text or "" for path in _INLINE_TEXTS for text in inline.iterfind(path))
        elif text := element.findtext(VALUE_TAG):
            value = self.shared_strings[int(text)] if is_text else _number(text)
        return self.col_counter, value


def _number(text: str) -> int | float:
    return float(text) if set(text) & {".", "e", "E"} else int(text)


@dataclass(frozen=True, slots=True)
class _Outline:
    """What has to be known about a sheet before its rows are read."""

    merged: dict[int, list[tuple[int, int]]]  # first row -> column and last row of cells merged downwards
    is_plain: bool  # no document type, so the fast XML parser is safe


class _WorkbookReader(ExcelReader):
    """Loads the cells and what is needed to understand them, nothing else.

    openpyxl refuses a whole file because of one page setting, colour or property that it does not know, and
    files written by web systems are full of these. Here they are never looked at.
    """

    def read(self) -> None:
        self._outlines: dict[str, _Outline] = {}
        self.read_manifest()
        self.read_strings()
        self.read_workbook()
        # Styles tell dates from numbers. Without them dates arrive as day numbers, as parse_date expects.
        with suppress(Exception):
            apply_stylesheet(self.archive, self.wb)

    def visible_sheets(self) -> list[Sheet]:
        sheets = [
            Sheet(sheet.name, partial(self._rows, link.target))
            for sheet, link in self.parser.find_sheets()
            if sheet.state == "visible" and "chartsheet" not in link.Type and link.target in self.valid_files
        ]
        if len(sheets) > MAX_SHEETS:
            raise ImportFailed("file_unpacks_too_large")
        return sheets

    def _outline(self, path: str) -> _Outline:
        """The merged cells stand below all rows, so they are looked up before, once for every sheet."""
        if path in self._outlines:
            return self._outlines[path]
        found: set[tuple[bytes, ...]] = set()
        is_plain, rest = True, b""
        with self.archive.open(path) as source:
            while chunk := source.read(MB):
                rest = rest[-100:] + chunk
                found.update(_MERGED.findall(rest))
                is_plain = is_plain and not _DOCTYPE.search(rest)
        merged: dict[int, list[tuple[int, int]]] = {}
        for column, first, last in found:
            if first != last:
                place = column_index_from_string(column.decode()), int(last)
                merged.setdefault(int(first), []).append(place)
        self._outlines[path] = _Outline(merged, is_plain)
        return self._outlines[path]

    def _rows(self, path: str) -> Iterator[Row]:
        book: Any = self.wb
        outline = self._outline(path)
        iterparse: Any = ElementTree.iterparse if outline.is_plain else careful_iterparse
        above: dict[int, tuple[Any, int]] = {}  # column -> value of the merged cell and its last row
        hidden: set[int] = set()
        previous = 0
        with _broken_file(), self.archive.open(path) as source:
            parser: Any = _SheetParser(
                source,
                self.shared_strings,
                data_only=True,
                epoch=book.epoch,
                date_formats=book._date_formats,
                timedelta_formats=book._timedelta_formats,
            )
            for _event, element in iterparse(source):
                if element.tag == COL_TAG and element.get("hidden") in ("1", "true"):
                    last = min(int(element.get("max")), MAX_COLUMNS)
                    hidden.update(range(int(element.get("min")), last + 1))
                elif element.tag == ROW_TAG:
                    number, cells = parser.parse_row(element)
                    element.clear()
                    if number > EXCEL_ROWS:
                        raise ImportFailed("file_broken")
                    yield from repeat((), number - previous - 1)  # rows that the file leaves out
                    previous = number
                    places = {column: value for column, value in cells if column <= MAX_COLUMNS}
                    places |= {
                        column: value
                        for column, (value, last) in above.items()
                        if number <= last and places.get(column) is None
                    }
                    above |= {
                        column: (places.get(column), last) for column, last in outline.merged.get(number, ())
                    }
                    yield _cells_in_order(places, hidden)
                elif element.tag == DATA_TAG:
                    return


def _cells_in_order(places: Mapping[int, Any], hidden: Collection[int]) -> Row:
    """A row from cells by column, counted from 1; empty cells may be missing."""
    return plain_row(
        None if column in hidden else places.get(column) for column in range(1, max(places, default=0) + 1)
    )


def _workbook_sheets(source: BinaryIO) -> list[Sheet]:
    with _broken_file():
        reader = _WorkbookReader(source, read_only=True, data_only=True, keep_links=False)
        reader.read()
        return reader.visible_sheets()


def _check_text(path: Path, head: bytes) -> None:
    """Refuse files that are certainly not CSV, naming the reason when the user can do something about it."""
    if head.startswith(_OLE):
        with path.open("rb") as source, mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ) as content:
            is_encrypted = content.find(_ENCRYPTED) >= 0
        raise ImportFailed("file_has_password" if is_encrypted else "file_not_xlsx")
    if head.startswith(_UTF16):
        return
    text = head.removeprefix(codecs.BOM_UTF8).lstrip()
    if text.startswith(b"<"):  # web systems like to save an HTML or XML table under the name .xls
        raise ImportFailed("file_not_xlsx")
    if _BINARY.search(head) or text.startswith((b"{", b"[")):
        raise ImportFailed("file_not_table")


def _csv_sheet(path: Path, head: bytes) -> Sheet:
    encoding = _csv_encoding(path, head)
    with path.open(encoding=encoding, errors="replace", newline="") as source:
        sample = source.read(HEAD_BYTES)
    if encoding == "cp1251" and len(_LOST_LETTER.findall(sample)) > MAX_LOST:
        raise ImportFailed("file_letters_lost")
    marker = re.match(r"sep=([,;\t])\r?\n", sample)  # a hint that Excel writes for itself
    delimiter = marker[1] if marker else _csv_delimiter(sample)

    def open_rows() -> Iterator[Row]:
        with _broken_file(), path.open(encoding=encoding, errors="replace", newline="") as source:
            for values in csv.reader(_lines(source), delimiter=delimiter):
                yield plain_row(values[:MAX_COLUMNS])

    return Sheet("", open_rows)


def _lines(source: TextIO) -> Iterator[str]:
    while line := source.readline(MAX_LINE):
        if len(line) == MAX_LINE:
            raise ImportFailed("file_not_table")
        yield line.replace("\0", "")


def _csv_encoding(path: Path, head: bytes) -> str:
    """UTF-16 and UTF-8 announce or prove themselves; anything else is the old Cyrillic Windows encoding."""
    if head.startswith(_UTF16):
        return "utf-16"
    if head.startswith(codecs.BOM_UTF8):
        return "utf-8-sig"
    decoder = codecs.getincrementaldecoder("utf-8")()
    try:
        with path.open("rb") as source:
            while chunk := source.read(MB):
                decoder.decode(chunk)
        decoder.decode(b"", final=True)
    except UnicodeDecodeError:
        return "cp1251"
    return "utf-8"


def _csv_delimiter(sample: str) -> str:
    """The separator that splits the most lines into the same number of columns (at least two)."""
    complete_lines = sample.rpartition("\n")[0] or sample

    def score(delimiter: str) -> tuple[int, int]:
        reader = csv.reader(io.StringIO(complete_lines, newline=""), delimiter=delimiter)
        widths = Counter(len(row) for row in reader if len(row) > 1)
        return max(((lines, width) for width, lines in widths.items()), default=(0, 0))

    return max(_DELIMITERS, key=score)
