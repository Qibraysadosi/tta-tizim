"""Options of the filters and the state of the data, for every page (TZ 4.8)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from app.api.deps import CurrentUser, Db, require
from app.core.permissions import Permission
from app.models import Course, District, Lead, Operator, Organization, Source
from app.schemas.indicators import Named
from app.schemas.meta import DistrictOption, Meta, Option, OrganizationName
from app.services.app_settings import load_settings
from app.services.importers.freshness import source_freshness
from app.services.metrics.filters import has_work_data

Viewer = Annotated[CurrentUser, Depends(require(Permission.OVERVIEW_VIEW))]

router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("", summary="Filter options and freshness of the data")
def show_meta(db: Db, user: Viewer) -> Meta:
    """Entries that are no longer active stay in the lists, because old leads still refer to them.

    Operators whose work is not counted in reports are left out: choosing one would always give nothing.
    """
    own = user.operator_scope
    in_filter = Operator.counts_in_reports if own is None else Operator.id == own
    organization = db.scalar(select(Organization).order_by(Organization.id).limit(1))
    courses = db.scalars(select(Course).order_by(Course.sort_order, Course.name))
    districts = db.scalars(select(District).order_by(District.sort_order, District.name, District.id))
    sources = db.scalars(select(Source).order_by(Source.sort_order, Source.id))
    operators = db.scalars(select(Operator).where(in_filter).order_by(Operator.display_name, Operator.id))
    first_day, last_day = db.execute(select(func.min(Lead.received_day), func.max(Lead.received_day))).one()
    return Meta(
        organization=OrganizationName.model_validate(organization) if organization else None,
        courses=[Option.model_validate(row) for row in courses],
        districts=[DistrictOption.model_validate(row) for row in districts],
        sources=[Named.model_validate(row) for row in sources],
        operators=[Option(id=row.id, name=row.display_name, is_active=row.is_active) for row in operators],
        first_day=first_day,
        last_day=last_day,
        has_work=has_work_data(db),
        freshness=source_freshness(db, load_settings(db).freshness),
    )
