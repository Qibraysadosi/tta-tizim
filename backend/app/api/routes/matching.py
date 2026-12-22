"""The page "Vaucher solishtirish": one simple table (TZ 4.6, 4.8 page 6)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import CurrentUser, Db, require
from app.api.filters import ReportFilters
from app.core.permissions import Permission
from app.schemas.common import PageQuery
from app.schemas.matching import MatchPage, MatchSearch
from app.services.lead_queries import find_matches

Viewer = Annotated[CurrentUser, Depends(require(Permission.ALL_VIEW))]

router = APIRouter(prefix="/matching", tags=["matching"])


@router.get("", summary="Who is in the voucher system")
def list_matches(
    db: Db,
    user: Viewer,
    filters: ReportFilters,
    search: Annotated[MatchSearch, Query()],
    paging: Annotated[PageQuery, Query()],
) -> MatchPage:
    """Leads of the period, or the current rows of the "Kursga yozilganlar" sheet.

    The sheet knows neither dates nor districts, sources or operators: only the course filter applies to it.
    """
    return find_matches(db, filters, search, paging, full_phones=user.can(Permission.PHONES_VIEW))
