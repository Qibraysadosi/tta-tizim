"""The home page (TZ 4.8, page 2)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, Db, require
from app.api.filters import ReportFilters
from app.core.permissions import Permission
from app.schemas.overview import Overview
from app.services.app_settings import load_settings
from app.services.overview import build_overview

Viewer = Annotated[CurrentUser, Depends(require(Permission.OVERVIEW_VIEW))]

router = APIRouter(prefix="/overview", tags=["overview"])


@router.get("", summary="Tiles, chart and alerts of the home page")
def show_overview(db: Db, user: Viewer, filters: ReportFilters) -> Overview:
    """An operator gets numbers about the leads he has worked on, and about his work.

    The tiles about today and this week and the chart do not depend on the chosen period.
    """
    return build_overview(db, filters, load_settings(db), sees_all=user.can(Permission.ALL_VIEW))
