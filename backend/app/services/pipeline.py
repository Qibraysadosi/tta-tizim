"""Recalculation steps that follow an import, in the order they depend on each other."""

from __future__ import annotations

from app.services.duplicates import link_duplicates
from app.services.importers.base import ImportContext
from app.services.leads_state import refresh_leads


def after_import(ctx: ImportContext) -> None:
    """Bring derived data up to date after an importer has written its rows (the caller commits)."""
    if ctx.touched_leads:
        refresh_leads(ctx.db, ctx.settings, ctx.touched_leads)
        link_duplicates(ctx.db, ctx.touched_leads)
