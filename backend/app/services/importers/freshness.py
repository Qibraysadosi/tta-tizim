"""How old the data of each source are. Old data must be visible as old on every page (TZ 4.8).

The day of the upload alone does not tell it: an export of last week that is uploaded today is still of last
week. So every import remembers the last day that its file tells about, if it tells about days at all.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import local_day, local_today, utc_now
from app.models import ImportBatch
from app.models.enums import ImportKind, ImportStatus
from app.schemas.imports import SourceFreshness
from app.services.app_settings import FreshnessSettings

# In the options of a finished import: the last day inside its file.
DATA_UNTIL = "data_until"
# Something happens in these on every working day. The voucher list may have no new application for a week and
# is not old, so there the last day is only shown.
DAILY = (ImportKind.TELEGRAM, ImportKind.ATTENDANCE, ImportKind.ADS)


def last_day_inside(kind: ImportKind, summary: Mapping[str, Any]) -> date | None:
    """The last day that a file tells about, from the result of its import."""
    if kind == ImportKind.TELEGRAM:
        moments = [chat["last_at"] for chat in summary.get("chats", ()) if chat["last_at"]]
        return local_day(datetime.fromisoformat(max(moments))) if moments else None
    return date.fromisoformat(summary["last_day"]) if summary.get("last_day") else None


def source_freshness(db: Session, limits: FreshnessSettings) -> list[SourceFreshness]:
    """One entry per kind of data. A source that was never imported counts as stale."""
    until = func.max(ImportBatch.options[DATA_UNTIL].as_string())
    query = (
        select(ImportBatch.kind, func.max(ImportBatch.finished_at), until)
        .where(ImportBatch.status == ImportStatus.DONE)
        .group_by(ImportBatch.kind)
    )
    known = {kind: (moment, day) for kind, moment, day in db.execute(query)}
    now, today = utc_now(), local_today()
    result = []
    for kind in ImportKind:
        limit = timedelta(days=getattr(limits, f"{kind}_days"))
        last, day = known.get(kind, (None, None))
        data_until = date.fromisoformat(day) if day else None
        as_of = local_day(last) if last else None
        if as_of and data_until and kind in DAILY:
            as_of = min(as_of, data_until)
        is_stale = last is None or as_of is None or now - last > limit or today - as_of > limit
        result.append(
            SourceFreshness(
                kind=kind,
                last_import_at=last,
                data_until=data_until,
                as_of=as_of,
                is_stale=is_stale,
                limit_days=limit.days,
            )
        )
    return result
