"""The way of a lead from the application to the end of the course (TZ 4.7, QARORLAR 21)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from sqlalchemy import ColumnElement, Label, Row, func, or_, select, true
from sqlalchemy.orm import Session

from app.models import Lead
from app.models.enums import LeadStatus
from app.services.metrics.coverage import FINISHED, IN_VOUCHER, STUDYING, has_voucher_data, with_voucher
from app.services.metrics.filters import (
    GROUP_COLUMNS,
    Filters,
    GroupBy,
    GroupKey,
    lead_conditions,
    nothing_arrived,
    share,
)


class Stage(StrEnum):
    LEAD = "lead"
    PROCESSED = "processed"
    KELADI = "keladi"
    VOUCHER = "voucher"
    STUDYING = "studying"
    FINISHED = "finished"


# What puts a lead at a stage, in the order of the funnel.
CONDITIONS: dict[Stage, ColumnElement[bool]] = {
    Stage.LEAD: true(),
    Stage.PROCESSED: Lead.events_count > 0,
    Stage.KELADI: Lead.current_status == LeadStatus.KELADI,
    Stage.VOUCHER: IN_VOUCHER,
    Stage.STUDYING: or_(STUDYING, FINISHED),
    Stage.FINISHED: FINISHED,
}
FROM_VOUCHER_LIST = frozenset({Stage.VOUCHER, Stage.STUDYING, Stage.FINISHED})


@dataclass(frozen=True, slots=True)
class StageCount:
    """Leads at one stage; all four are None when the stage needs a voucher list and none was imported."""

    stage: Stage
    count: int | None  # reached this stage or a later one, so the numbers never grow along the funnel
    direct: int | None  # meet the condition of this very stage
    step_share: float | None  # part of the previous stage; None for the first stage
    total_share: float | None  # part of all leads


Funnel = tuple[StageCount, ...]


@dataclass(frozen=True, slots=True)
class FunnelGroup:
    """Funnel of the leads that share one course, district, source, status or day."""

    key: GroupKey
    stages: Funnel


def funnel(db: Session, filters: Filters) -> Funnel | None:
    """The six stages for the leads of a period; None when nothing arrived in it."""
    query = with_voucher(select(*_counters()).select_from(Lead)).where(*lead_conditions(filters))
    stages = _stages(db.execute(query).one(), has_voucher_data(db))
    return stages if stages[0].count or not nothing_arrived(db, filters) else None


def funnel_by(db: Session, filters: Filters, by: GroupBy) -> list[FunnelGroup]:
    """One funnel per course, district or source to compare them; the largest group first."""
    key = GROUP_COLUMNS[by]
    query = (
        with_voucher(select(key.label("key"), *_counters()).select_from(Lead))
        .where(*lead_conditions(filters))
        .group_by(key)
        .order_by(func.count().desc(), key.nulls_last())
    )
    is_known = has_voucher_data(db)
    return [FunnelGroup(row.key, _stages(row, is_known)) for row in db.execute(query)]


def _counters() -> list[Label[int]]:
    conditions = list(CONDITIONS.values())
    counters = []
    for position, stage in enumerate(CONDITIONS):
        reached = or_(*conditions[position:])
        counters.append(func.count().filter(reached).label(f"{stage}_count"))
        counters.append(func.count().filter(conditions[position]).label(f"{stage}_direct"))
    return counters


def _stages(row: Row[Any], has_vouchers: bool) -> Funnel:
    stages: list[StageCount] = []
    for stage in Stage:
        is_known = has_vouchers or stage not in FROM_VOUCHER_LIST
        count = getattr(row, f"{stage}_count") if is_known else None
        direct = getattr(row, f"{stage}_direct") if is_known else None
        step = share(count, stages[-1].count) if stages else None
        stages.append(StageCount(stage, count, direct, step, share(count, row.lead_count)))
    return tuple(stages)
