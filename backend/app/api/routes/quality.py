"""Quality of the data (TZ 4.7)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import Db, require
from app.api.filters import ReportFilters
from app.core.permissions import Permission
from app.schemas.indicators import Period
from app.schemas.quality import CardDefects, Quality
from app.services.metrics.quality import data_quality

router = APIRouter(prefix="/quality", tags=["quality"], dependencies=[Depends(require(Permission.ALL_VIEW))])


@router.get("", summary="Defects of the lead cards")
def show_quality(db: Db, filters: ReportFilters) -> Quality:
    """How many cards lack a valid phone, a known course or district, or could not be read."""
    result = data_quality(db, filters)
    defects = CardDefects.model_validate(result) if result else None
    return Quality(period=Period.of(filters), defects=defects)
