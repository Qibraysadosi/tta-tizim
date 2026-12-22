"""The funnel page (TZ 4.8, page 5)."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import Db, require
from app.api.filters import ReportFilters
from app.core.permissions import Permission
from app.schemas.funnel import Funnel, FunnelGroup, FunnelGroupBy, FunnelStage
from app.schemas.indicators import Named, NamedDistrict, Period
from app.services.lead_queries import course_names, district_names, source_names
from app.services.metrics.coverage import Coverage, coverage_by, voucher_coverage
from app.services.metrics.filters import Filters, GroupBy
from app.services.metrics.funnel import Stage, StageCount, funnel, funnel_by

NAMES: dict[GroupBy, Callable[[Session], Mapping[int | None, Named]]] = {
    GroupBy.COURSE: course_names,
    GroupBy.DISTRICT: district_names,
    GroupBy.SOURCE: source_names,
}

router = APIRouter(prefix="/funnel", tags=["funnel"], dependencies=[Depends(require(Permission.ALL_VIEW))])


@router.get("", summary="Stages from the application to the end of the course")
def show_funnel(db: Db, filters: ReportFilters, group_by: FunnelGroupBy | None = None) -> Funnel:
    """The leads that arrived in the period; `group_by` adds one funnel per course, district or source."""
    return Funnel(
        period=Period.of(filters),
        stages=_stages(funnel(db, filters) or (), voucher_coverage(db, filters)),
        groups=_groups(db, filters, group_by) if group_by else [],
    )


def _groups(db: Session, filters: Filters, by: GroupBy) -> list[FunnelGroup]:
    names = NAMES[by](db)
    coverage = {group.key: group.coverage for group in coverage_by(db, filters, by)}
    groups = []
    for group in funnel_by(db, filters, by):
        entry = names.get(group.key if isinstance(group.key, int) else None)
        groups.append(
            FunnelGroup(
                id=entry.id if entry else None,
                name=entry.name if entry else None,
                region=entry.region if isinstance(entry, NamedDistrict) else None,
                stages=_stages(group.stages, coverage.get(group.key)),
            )
        )
    return groups


def _stages(stages: Iterable[StageCount], coverage: Coverage | None) -> list[FunnelStage]:
    return [
        FunnelStage(
            stage=item.stage,
            count=item.count,
            direct=item.direct,
            step_share=item.step_share,
            total_share=item.total_share,
            to_check=coverage.to_check if coverage and item.stage == Stage.VOUCHER else None,
        )
        for item in stages
    ]
