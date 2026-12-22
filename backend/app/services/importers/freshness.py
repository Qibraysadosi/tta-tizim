"""When each data source was last imported. Old data must be visible as old on every page (TZ 4.8)."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import utc_now
from app.models import ImportBatch
from app.models.enums import ImportKind, ImportStatus
from app.schemas.imports import SourceFreshness
from app.services.app_settings import FreshnessSettings


def source_freshness(db: Session, limits: FreshnessSettings) -> list[SourceFreshness]:
    """One entry per kind of data. A source that was never imported counts as stale."""
    query = (
        select(ImportBatch.kind, func.max(ImportBatch.finished_at))
        .where(ImportBatch.status == ImportStatus.DONE)
        .group_by(ImportBatch.kind)
    )
    last_import = dict(db.execute(query).tuples().all())
    now = utc_now()
    result = []
    for kind in ImportKind:
        days: int = getattr(limits, f"{kind}_days")
        last = last_import.get(kind)
        is_stale = last is None or now - last > timedelta(days=days)
        result.append(SourceFreshness(kind=kind, last_import_at=last, is_stale=is_stale, limit_days=days))
    return result
