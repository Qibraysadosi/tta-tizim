"""Recalculation steps that follow an import, in the order they depend on each other."""

from __future__ import annotations

from sqlalchemy import select

from app.models import SheetEnrollment
from app.models.enums import ImportKind
from app.services.duplicates import link_duplicates
from app.services.importers.base import ImportContext
from app.services.leads_state import refresh_leads
from app.services.matching import recompute_matches
from app.services.metrics.daily import rebuild_daily


def after_import(ctx: ImportContext) -> None:
    """Bring derived data up to date after an importer has written its rows (the caller commits).

    Lead state → repeated applications → matches with the voucher list → daily counters. Advert spend feeds
    none of them: its indicators are computed when they are shown.
    """
    db, settings, kind = ctx.db, ctx.settings, ctx.batch.kind
    if kind is ImportKind.ADS:
        return
    if ctx.touched_leads:
        refresh_leads(db, settings, ctx.touched_leads)
        link_duplicates(db, ctx.touched_leads)
    if kind is ImportKind.TELEGRAM:
        recompute_matches(db, settings.matching, lead_ids=ctx.touched_leads)
    elif kind is ImportKind.SHEET:
        recompute_matches(db, settings.matching, sheet_ids=db.scalars(select(SheetEnrollment.id)).all())
    else:  # the list of citizens itself has changed: everybody may be affected
        recompute_matches(db, settings.matching)
    rebuild_daily(db, settings)
