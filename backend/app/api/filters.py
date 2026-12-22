"""The filters of the pages: a period, courses, districts, sources and operators (TZ 4.7, 4.8).

    @router.get("")
    def show_funnel(db: Db, filters: ReportFilters) -> Funnel:

A route also has to say who may call it (`require`), these filters only narrow what an operator gets.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, get_current_user
from app.api.errors import ApiError
from app.core.clock import local_today
from app.schemas.common import Day, RowId
from app.schemas.indicators import FilterIds
from app.services.metrics.filters import Filters

DEFAULT_DAYS = 30
MAX_DAYS = 731  # two years, one of them a leap year


class FilterQuery(BaseModel):
    """The query parameters. Several values of one parameter mean "any of them"."""

    first: Day | None = Field(
        default=None, alias="from", description=f"First Tashkent day; by default {DEFAULT_DAYS} days in all"
    )
    last: Day | None = Field(default=None, alias="to", description="Last day, included; by default today")
    course_id: FilterIds = Field(default=[], description="0: the course was not recognised")
    district_id: FilterIds = Field(default=[], description="0: the district was not recognised")
    source_id: list[RowId] = Field(default=[], max_length=300, description="Every lead has a source")
    operator_id: FilterIds = Field(
        default=[],
        description="Leads this operator has worked on; 0: nobody knows who it was. "
        "Operators always get their own data, whatever stands here",
    )


def report_filters(
    user: Annotated[CurrentUser, Depends(get_current_user)], query: Annotated[FilterQuery, Query()]
) -> Filters:
    """The filters of a request, limited to the operator behind the account if there is one."""
    last = query.last or local_today()
    first = query.first or last - timedelta(days=DEFAULT_DAYS - 1)
    if first > last:
        raise ApiError(422, "period_reversed")
    if (last - first).days >= MAX_DAYS:
        raise ApiError(422, "period_too_long", max_days=MAX_DAYS)
    own = user.operator_scope
    return Filters(
        first,
        last,
        course_ids=tuple(query.course_id),
        district_ids=tuple(query.district_id),
        source_ids=tuple(query.source_id),
        operator_ids=tuple(query.operator_id) if own is None else (own,),
    )


ReportFilters = Annotated[Filters, Depends(report_filters)]
