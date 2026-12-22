"""Recalculation steps that follow an import, in the order they depend on each other."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.enums import ImportKind


def after_import(db: Session, kind: ImportKind) -> None:
    """Bring derived data up to date after new rows of `kind` have been written (the caller commits)."""
