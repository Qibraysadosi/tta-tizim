"""Starting content of the dictionaries: districts, courses, lead sources and the training centre itself.

The JSON files in `seed_data` are only a starting point: from then on the owner edits the dictionaries on the
Settings page. That is why a row that already exists is never touched again, not even to add a new spelling.
Sources of the data and the choices behind it are described in docs/LUGATLAR.md.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import Course, District, Organization, Source

SEED_DIR = Path(__file__).parent / "seed_data"


@dataclass(frozen=True, slots=True)
class SeedReport:
    """Number of rows added to each dictionary; all zeros when nothing was missing."""

    districts: int
    courses: int
    sources: int
    organizations: int


def ensure_defaults(db: Session) -> SeedReport:
    """Add the default rows that are missing. Safe to run at every start; the caller commits.

    A course the owner entered by hand counts as present by its name: a second copy would split the numbers
    in every report. The organisation is only added to an empty table: the owner may rename it completely.
    """
    has_organization = db.scalar(select(Organization.id).limit(1)) is not None
    return SeedReport(
        districts=_add_missing(db, District, "districts", "code"),
        courses=_add_missing(db, Course, "courses", "code", "name"),
        sources=_add_missing(db, Source, "sources", "code"),
        organizations=0 if has_organization else _add_missing(db, Organization, "organizations", "name"),
    )


def read_seed(name: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = json.loads((SEED_DIR / f"{name}.json").read_text(encoding="utf-8"))
    return rows


def _add_missing(db: Session, model: type[Base], seed_name: str, *keys: str) -> int:
    """Insert the default rows that no existing row matches by any of `keys`."""
    rows = read_seed(seed_name)
    for key in keys:
        taken = set(db.scalars(select(getattr(model, key))))
        rows = [row for row in rows if row[key] not in taken]
    db.add_all(model(**row) for row in rows)
    db.flush()
    return len(rows)
