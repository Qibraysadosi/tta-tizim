"""Which column of a file feeds which field: guesses, the owner's answers, and their use during the import.

The columns of the real files are not known in advance (TZ 2.4, 4.9). So every tabular importer only declares
the fields it wants, the wizard asks which column is which, and the answer is remembered for the next file
with the same headers. A tabular importer looks like this:

    class SheetImporter(TabularImporter):
        kind = ImportKind.SHEET
        fields = (FieldSpec("name", (r"^f ?i ?sh", r"^ism"), required=True), ...)
        marker = (r"tanlagan kurs",)

        def run(self, ctx: ImportContext) -> None:
            with open_mapped(ctx, self.fields) as source:
                for table in source.tables:
                    for record in table.records():
                        record.text("name"), parse_date(record.get("added_on")), ...
"""

from __future__ import annotations

import hashlib
import re
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.core.clock import utc_now
from app.models import ImportMapping
from app.models.enums import ImportKind
from app.services.importers.base import ColumnMapping, ImportContext, ImportFailed
from app.services.importers.tabular import (
    ABOVE,
    SHEET_NAME,
    Cell,
    Header,
    Record,
    Sheet,
    Table,
    as_text,
    open_sheets,
    parse_date,
    parse_number,
)
from app.services.importers.tabular import read_tables as tables_of
from app.services.normalize import normalize_text, split_phones

FieldKind = Literal["text", "date", "number", "phone", "status"]


@dataclass(frozen=True, slots=True)
class FieldSpec:
    """One value an importer wants from the file.

    `patterns` are regular expressions for the normalised header (Latin, lower case, no punctuation), so one
    pattern serves both alphabets. They go from the most to the least telling.
    """

    name: str
    patterns: tuple[str, ...]
    kind: FieldKind = "text"
    required: bool = False
    shared: bool = False  # may read a column that another field already uses
    in_title: str = ""  # finds the value in a line above the table that speaks for all its rows
    # For "status" fields: code -> patterns of the normalised text that mean it.
    codes: Mapping[str, tuple[str, ...]] = field(default_factory=dict)


class TabularImporter(ABC):
    """An importer whose file is a table. The wizard and the detector work from its declarations."""

    kind: ImportKind
    fields: tuple[FieldSpec, ...]
    # Patterns of headers, titles or sheet names that only this kind of file has.
    marker: tuple[str, ...]
    # Questions of the wizard with their default answers: yes or no, or a whole number above zero.
    options: Mapping[str, bool | int] = {}

    @abstractmethod
    def run(self, ctx: ImportContext) -> None: ...


# --- Guessing ---------------------------------------------------------------------------------------------


# Mistyped numbers do not make a phone column something else, so digits are enough here.
_LOOKS_RIGHT: dict[FieldKind, Callable[[Cell], bool]] = {
    "phone": lambda value: sum(char.isdigit() for char in as_text(value)) >= 5,
    "date": lambda value: parse_date(value) is not None,
    "number": lambda value: parse_number(value) is not None,
}
MOSTLY = 0.6


def suggest(
    headers: Iterable[Header], samples: Mapping[str, Sequence[Cell]], specs: Sequence[FieldSpec]
) -> dict[str, str]:
    """The most likely column (header key) of every field: by its title first, by its values on a tie."""
    candidates = [
        (-score, not spec.required, position, header.index, spec, header.key)
        for position, spec in enumerate(specs)
        for header in headers
        if (score := _score(spec, header.key, samples.get(header.key, ()))) > 0
    ]
    chosen: dict[str, str] = {}
    taken: set[str] = set()
    for *_, spec, key in sorted(candidates, key=lambda candidate: candidate[:4]):
        if spec.name not in chosen and (spec.shared or key not in taken):
            chosen[spec.name] = key
            taken.add(key)
    return chosen


def _score(spec: FieldSpec, key: str, samples: Sequence[Cell]) -> float:
    """0 when the column cannot be the field. Earlier patterns weigh more than anything the values say."""
    if key in (ABOVE, SHEET_NAME):  # only when no column of the file is the field
        return (2 if key == ABOVE else 1) if spec.in_title else 0
    rank = next((rank for rank, pattern in enumerate(spec.patterns) if re.search(pattern, key)), None)
    if rank is None:
        return _phone_share(samples) if spec.kind == "phone" else 0
    looks_right = _LOOKS_RIGHT.get(spec.kind)
    if looks_right is None or not samples:
        return 100 - rank
    share = sum(map(looks_right, samples)) / len(samples)
    return 100 - rank + share / 2 if share else 0


def _phone_share(samples: Sequence[Cell]) -> float:
    """Valid phones are unmistakable, so their column is found under any title. Dates and numbers are not."""
    valid = sum(any(phone.is_valid for phone in split_phones(as_text(value))) for value in samples)
    return valid / len(samples) if valid and valid >= MOSTLY * len(samples) else 0


# --- Tables of one file -----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class MappedTable:
    """A sheet and the columns that feed the fields in it."""

    table: Table
    columns: dict[str, str]

    @property
    def name(self) -> str:
        return self.table.name

    def has(self, *fields: str) -> bool:
        return all(name in self.columns for name in fields)

    def records(self) -> Iterator[Record]:
        return self.table.records(self.columns)


@dataclass(frozen=True, slots=True)
class MappedFile:
    tables: list[MappedTable]
    unreadable: list[str]  # names of sheets that have content but no header


@dataclass(frozen=True, slots=True)
class FileTables:
    """Everything the wizard needs to know about a file."""

    tables: list[Table]
    unreadable: list[str]
    specs: Sequence[FieldSpec]

    @property
    def relevant(self) -> list[Table]:
        """Sheets in which at least two fields are recognised; all sheets when there are none."""
        known = [t for t in self.tables if len(suggest(t.headers, t.samples(), self.specs)) > 1]
        return known or self.tables

    def headers(self) -> dict[str, Header]:
        """Columns of all relevant sheets: a workbook may keep groups and attendance on different sheets."""
        found: dict[str, Header] = {}
        for table in self.relevant:
            for header in table.headers:
                found.setdefault(header.key, header)
        return found

    def samples(self) -> dict[str, list[Cell]]:
        found: dict[str, list[Cell]] = {}
        for table in self.relevant:
            for key, values in table.samples().items():
                found[key] = found.get(key) or values
        return found

    def mapped(self, columns: Mapping[str, str]) -> list[MappedTable]:
        return [MappedTable(table, columns_for(table, columns, self.specs)) for table in self.tables]


def columns_for(table: Table, chosen: Mapping[str, str], specs: Sequence[FieldSpec]) -> dict[str, str]:
    """The owner's choice applied to one sheet.

    Sheets made by hand drift apart: "Telefon" in August is "Telefon raqami" in September. A chosen field
    whose header is missing here therefore takes the column that would be suggested for it.
    """
    found = {name: key for name, key in chosen.items() if key in table.keys}
    missing = [spec for spec in specs if spec.name in chosen and spec.name not in found]
    if not missing:
        return found
    free = [header for header in table.headers if header.key not in found.values()]
    return found | suggest(free, table.samples(), missing)


def read_tables(sheets: Iterable[Sheet], specs: Sequence[FieldSpec]) -> FileTables:
    """Find the header of every sheet with the help of the wanted fields."""
    hints = [spec.patterns for spec in specs]
    in_title = next((spec.in_title for spec in specs if spec.in_title), "")
    tables: list[Table] = []
    unreadable = []
    for sheet in sheets:
        if found := tables_of(sheet, hints, in_title):
            tables += found
        elif any(sheet.open_rows()):
            unreadable.append(sheet.name)
    return FileTables(tables, unreadable, specs)


@contextmanager
def open_tables(path: Path, specs: Sequence[FieldSpec]) -> Iterator[FileTables]:
    """The tables of an uploaded file. Raises ImportFailed when it has none."""
    with open_sheets(path) as sheets:
        source = read_tables(sheets, specs)
        if not source.tables:
            raise ImportFailed("header_not_found")
        yield source


@contextmanager
def open_mapped(ctx: ImportContext, specs: Sequence[FieldSpec]) -> Iterator[MappedFile]:
    """The uploaded file with the chosen columns, for the importer itself."""
    columns = ctx.mapping.columns if ctx.mapping else {}
    with open_tables(ctx.path, specs) as source:
        yield MappedFile(source.mapped(columns), source.unreadable)


def signature(headers: Iterable[Header]) -> str:
    """Identifies "a file with the same columns", in whatever order they stand.

    Day columns are left out: an attendance sheet has new ones every month.
    """
    names = sorted(h.key for h in headers if not h.is_day and h.key not in (ABOVE, SHEET_NAME))
    return hashlib.sha256("\n".join(names).encode()).hexdigest()


# --- Free-text statuses -----------------------------------------------------------------------------------


@dataclass(slots=True)
class ValueCount:
    raw: str  # the first spelling met in the file
    count: int = 0


def value_key(value: Cell) -> str:
    text = as_text(value)
    return normalize_text(text) or text.lower()


_NO_GROUP = re.compile(r"0*|yoq|net|null|none|guruhsiz|.*(biriktiril|tanlan|belgilan|kiritil)magan")


def group_key(code: str) -> str:
    """The code of a group for comparing: "MAS-01" and «МАС-01» are the same one. Empty when the text only
    says that there is no group: a dash, 0, "yo'q", "guruhga biriktirilmagan"."""
    key = normalize_text(code)
    return "" if _NO_GROUP.fullmatch(key) else key


def count_values(tables: Iterable[MappedTable], name: str) -> dict[str, ValueCount]:
    """Different texts of one field in the whole file, the most frequent first."""
    counts: dict[str, ValueCount] = {}
    for table in tables:
        if not table.has(name):
            continue
        for record in table.table.records({name: table.columns[name]}):
            text = record.text(name)
            counts.setdefault(value_key(text), ValueCount(text)).count += 1
    return dict(sorted(counts.items(), key=lambda item: -item[1].count))


def suggest_code(spec: FieldSpec, key: str) -> str | None:
    """The code whose pattern matches the normalised text."""
    matching = (code for code, patterns in spec.codes.items() if any(re.search(p, key) for p in patterns))
    return next(matching, None)


def value_code(mapping: ColumnMapping | None, name: str, value: Cell) -> str | None:
    """The code the owner chose for a free-text status; None for an empty cell or a text not yet answered."""
    if mapping is None or value is None:
        return None
    return mapping.values.get(name, {}).get(value_key(value))


# --- Checking the wizard's answer -------------------------------------------------------------------------


def check_columns(columns: Mapping[str, str], headers: Iterable[str], specs: Sequence[FieldSpec]) -> None:
    known = {spec.name: spec for spec in specs}
    available = set(headers)
    used: set[str] = set()
    for name, header in columns.items():
        if name not in known:
            raise ApiError(422, "mapping_unknown_field", field=name)
        if header not in available:
            raise ApiError(422, "mapping_unknown_header", field=name)
        if not known[name].shared:
            if header in used:
                raise ApiError(422, "mapping_header_used_twice", field=name)
            used.add(header)
    for spec in specs:
        if spec.required and spec.name not in columns:
            raise ApiError(422, "mapping_field_required", field=spec.name)


def check_values(
    values: Mapping[str, Mapping[str, str]], specs: Sequence[FieldSpec]
) -> dict[str, dict[str, str]]:
    """Codes chosen for free texts, keyed by the normalised text."""
    codes = {spec.name: spec.codes for spec in specs if spec.kind == "status"}
    for name, answers in values.items():
        if name not in codes:
            raise ApiError(422, "mapping_unknown_field", field=name)
        if not set(answers.values()) <= set(codes[name]):
            raise ApiError(422, "mapping_unknown_code", field=name)
    return {name: {value_key(raw): code for raw, code in answers.items()} for name, answers in values.items()}


def check_options(
    options: Mapping[str, bool | int], defaults: Mapping[str, bool | int]
) -> dict[str, bool | int]:
    for name, answer in options.items():
        if name not in defaults:
            raise ApiError(422, "mapping_unknown_option", option=name)
        if type(answer) is not type(defaults[name]) or (answer < 1 and answer is not False):
            raise ApiError(422, "mapping_option_invalid", option=name)
    return {**defaults, **options}


# --- Remembered answers -----------------------------------------------------------------------------------


def find_mapping(db: Session, kind: ImportKind, headers: Iterable[Header]) -> ImportMapping | None:
    """The answer given for a file with the same columns."""
    query = select(ImportMapping).where(
        ImportMapping.kind == kind, ImportMapping.signature == signature(headers)
    )
    return db.scalar(query)


def _answers(db: Session, kind: ImportKind) -> list[ImportMapping]:
    """All answers for this kind of file, the latest last."""
    latest = func.coalesce(ImportMapping.last_used_at, ImportMapping.created_at)
    return list(
        db.scalars(select(ImportMapping).where(ImportMapping.kind == kind).order_by(latest, ImportMapping.id))
    )


def remembered_columns(db: Session, kind: ImportKind, headers: Iterable[str]) -> dict[str, str]:
    """The latest choice, as far as its columns exist in the new file.

    One new column changes the signature and opens the wizard again; the old answers are offered there.
    """
    answers = _answers(db, kind)
    available = set(headers)
    return {name: key for name, key in answers[-1].columns.items() if key in available} if answers else {}


def remembered_values(db: Session, kind: ImportKind) -> dict[str, dict[str, str]]:
    """Codes of all free texts ever answered for this kind of file: field -> normalised text -> code."""
    answers = _answers(db, kind)
    return dict(answers[-1].value_map) if answers else {}


def save_mapping(
    db: Session,
    kind: ImportKind,
    headers: Sequence[Header],
    *,
    columns: Mapping[str, str],
    values: Mapping[str, Mapping[str, str]],
    options: Mapping[str, Any],
    user_id: int | None,
) -> ImportMapping:
    """Remember the wizard's answer for this set of columns, replacing an earlier one."""
    known = remembered_values(db, kind)
    mapping = find_mapping(db, kind, headers)
    if mapping is None:
        mapping = ImportMapping(kind=kind, signature=signature(headers))
        db.add(mapping)
    mapping.headers = [header.title for header in headers if not header.is_day]
    mapping.columns = dict(columns)
    mapping.options = dict(options)
    mapping.created_by_id = user_id
    mapping.last_used_at = utc_now()
    # What a status text means does not depend on the columns around it, so every mapping learns the answers.
    value_map = known | {name: {**known.get(name, {}), **codes} for name, codes in values.items()}
    for answer in _answers(db, kind):
        answer.value_map = value_map
    db.flush()
    return mapping
