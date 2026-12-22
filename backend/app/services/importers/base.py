"""Shared contract of all importers: what they receive, what they report, how they fail."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from sqlalchemy.orm import Session

from app.models import ImportBatch
from app.models.enums import ImportKind
from app.services.app_settings import AppSettings
from app.services.dictionaries import Dictionaries

MAX_STORED_ERRORS = 500


class ImportFailed(Exception):
    """The whole file cannot be imported. `code` is translated by the frontend (`import.error.<code>`)."""

    def __init__(self, code: str, **params: Any) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


class ImportQuestion(Exception):
    """The user has to confirm something before this file may change the database.

    The batch goes back to the column wizard, which explains `code` (`import.question.<code>`). Its answer
    counts for the same file: the importer finds `CONFIRMED` among the options and does not ask again.
    """

    def __init__(self, code: str, **params: Any) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


CONFIRMED = "confirmed"


@dataclass(frozen=True, slots=True)
class RowError:
    """One problem in one row. Holds the place and the kind of problem, never the whole personal record."""

    row: int | None
    code: str
    column: str | None = None
    params: dict[str, Any] = field(default_factory=dict)

    def as_json(self) -> dict[str, Any]:
        return {"row": self.row, "column": self.column, "code": self.code, "params": self.params}


@dataclass(slots=True)
class ImportReport:
    """Row counters shown in the import history. Every source row lands in exactly one of the four results."""

    new: int = 0
    updated: int = 0
    skipped: int = 0  # unchanged since the previous import, or intentionally ignored
    failed: int = 0
    errors: list[RowError] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)

    @property
    def total(self) -> int:
        return self.new + self.updated + self.skipped + self.failed

    def fail(self, row: int | None, code: str, column: str | None = None, **params: Any) -> None:
        """Count a row that could not be imported."""
        self.failed += 1
        self.note(row, code, column, **params)

    def note(self, row: int | None, code: str, column: str | None = None, **params: Any) -> None:
        """Remember a problem without rejecting the row (for example an unreadable optional date)."""
        if len(self.errors) < MAX_STORED_ERRORS:
            self.errors.append(RowError(row, code, column, params))


@dataclass(frozen=True, slots=True)
class ColumnMapping:
    """Which column feeds which field (field -> normalised header), plus codes for free-text values."""

    columns: dict[str, str]
    values: dict[str, dict[str, str]] = field(default_factory=dict)


@dataclass(slots=True)
class ImportContext:
    db: Session
    batch: ImportBatch
    path: Path
    dictionaries: Dictionaries
    settings: AppSettings
    mapping: ColumnMapping | None = None
    options: dict[str, Any] = field(default_factory=dict)
    report: ImportReport = field(default_factory=ImportReport)
    # Leads whose card or events changed; services/pipeline.py recomputes only these.
    touched_leads: set[int] = field(default_factory=set)


class Importer(Protocol):
    """Writes one file into the database through `ctx.db` and counts rows in `ctx.report`.

    Importers flush but never commit; the batch life cycle belongs to importers/service.py.
    """

    kind: ImportKind

    def run(self, ctx: ImportContext) -> None: ...
