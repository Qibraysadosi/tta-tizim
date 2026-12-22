"""docs/MALUMOT-LUGATI.md must describe exactly the tables, columns and codes that exist (TZ 4.3)."""

from __future__ import annotations

import re
from collections.abc import Iterator
from enum import StrEnum
from pathlib import Path

import pytest
from sqlalchemy import Column, Integer, MetaData, String, Table

import app.models  # noqa: F401 - registers every table on Base.metadata
from app.db.base import Base
from app.models import enums
from app.services.app_settings import SECTIONS

DOCUMENT = Path(__file__).resolve().parents[2] / "docs" / "MALUMOT-LUGATI.md"
COLUMNS_HEADER = "| Maydon | Turi | Izoh |"
CODES_HEADER = "| Kod | Ma'nosi |"

# Every closed set of codes: the enums, and the sections of the `settings` table.
CODES: dict[str, set[str]] = {
    name: {str(code) for code in item}
    for name, item in vars(enums).items()
    if isinstance(item, type) and issubclass(item, StrEnum) and item is not StrEnum
} | {"SECTIONS": set(SECTIONS)}


def find_problems(text: str, metadata: MetaData) -> list[str]:
    """Every difference between the document and the schema, one readable line each."""
    parts = re.split(r"^#{2,3} ", text, flags=re.MULTILINE)
    sections = {match[1]: part for part in parts if (match := re.match(r"`(\w+)`", part))}
    tables = dict(metadata.tables)
    problems = [f"{name}: the table has no section" for name in tables.keys() - sections.keys()]
    problems += [f"{name}: there is no such table" for name in sections.keys() - tables.keys()]
    for name in tables.keys() & sections.keys():
        problems += [f"{name}.{problem}" for problem in _column_problems(sections[name], tables[name])]
    return sorted(problems)


def _column_problems(section: str, table: Table) -> Iterator[str]:
    columns = {column.name: column for column in table.columns}
    described = {
        name.strip("`"): (kind, note)
        for rows in _markdown_tables(section, COLUMNS_HEADER)
        for name, kind, note in rows
    }
    for name in columns.keys() - described.keys():
        yield f"{name}: the column is not described"
    for name in described.keys() - columns.keys():
        yield f"{name}: there is no such column"
    for name in columns.keys() & described.keys():
        kind, note = described[name]
        if not note:
            yield f"{name}: the explanation is empty"
        if kind.endswith("?") != columns[name].nullable:
            yield f"{name}: nullable is {columns[name].nullable}, but the type says {kind!r}"


def _markdown_tables(text: str, header: str) -> list[list[list[str]]]:
    """Cells of every table with this header line, without the header itself."""
    bodies = re.findall(rf"^{re.escape(header)}\n\|[-|]+\|\n((?:\|.*\n?)+)", text, flags=re.MULTILINE)
    return [
        [[cell.strip() for cell in line.split("|")[1:-1]] for line in body.splitlines()] for body in bodies
    ]


def test_document_matches_the_schema() -> None:
    assert find_problems(DOCUMENT.read_text(encoding="utf-8"), Base.metadata) == []


@pytest.mark.parametrize("name", CODES)
def test_every_code_is_explained(name: str) -> None:
    tables = _markdown_tables(DOCUMENT.read_text(encoding="utf-8"), CODES_HEADER)
    documented = [{code.strip("`") for code, meaning in rows if meaning} for rows in tables]
    closest = min(documented, key=lambda codes: len(codes ^ CODES[name]))
    assert closest == CODES[name]


# --- The check itself, on an invented table -----------------------------------------------------------

ID = "| `id` | butun son, PK | Ichki raqam |"
NICK = "| `nick` | matn? | Taxallusi |"


def _document(*rows: str) -> str:
    return "\n".join(["## 1. Jadvallar", "", "### `people`", "", COLUMNS_HEADER, "|---|---|---|", *rows])


@pytest.mark.parametrize(
    ("text", "problems"),
    [
        (_document(ID, NICK), []),
        (_document(ID), ["people.nick: the column is not described"]),
        (_document(ID, NICK, "| `age` | butun son | Yoshi |"), ["people.age: there is no such column"]),
        (_document(ID, "| `nick` | matn? | |"), ["people.nick: the explanation is empty"]),
        (
            _document(ID, "| `nick` | matn | Taxallusi |"),
            ["people.nick: nullable is True, but the type says 'matn'"],
        ),
        ("## 1. Jadvallar\n", ["people: the table has no section"]),
        (_document(ID, NICK) + "\n\n### `cars`\n", ["cars: there is no such table"]),
    ],
)
def test_every_kind_of_difference_is_reported(text: str, problems: list[str]) -> None:
    metadata = MetaData()
    Table("people", metadata, Column("id", Integer, primary_key=True), Column("nick", String))
    assert find_problems(text, metadata) == problems
