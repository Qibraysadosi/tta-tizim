"""The way of a lead from the application to the end of the course (TZ 4.7, QARORLAR 21)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from sqlalchemy import ColumnElement, Label, Row, Select, func, or_, select, true
from sqlalchemy.orm import Session

from app.models import Lead
from app.models.enums import LeadStatus
from app.services.metrics.coverage import FINISHED, IN_VOUCHER, STUDYING, has_voucher_data, with_voucher
from app.services.metrics.filters import (
    Filters,
    GroupBy,
    GroupKey,
    grouped,
    lead_conditions,
    nothing_arrived,
    share,
)
from app.services.metrics.leads import has_answers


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
# Stages that are only known from the work of the operators, and from the voucher list.
FROM_OPERATORS = frozenset({Stage.PROCESSED, Stage.KELADI})
FROM_VOUCHER_LIST = frozenset({Stage.VOUCHER, Stage.STUDYING, Stage.FINISHED})


@dataclass(frozen=True, slots=True)
class StageCount:
    """Leads at one stage; all four are None when what the stage is known from was never imported."""

    stage: Stage
    count: int | None  # reached this stage or a later one, so the numbers never grow along the funnel
    direct: int | None  # meet the condition of this very stage
    step_share: float | None  # part of the previous stage; None for the first stage and after an unknown one
    total_share: float | None  # part of all leads


Funnel = tuple[StageCount, ...]


@dataclass(frozen=True, slots=True)
class FunnelGroup:
    """Funnel of the leads that share one course, district, source, status or day."""

    key: GroupKey
    stages: Funnel


def funnel(db: Session, filters: Filters) -> Funnel | None:
    """The six stages for the leads of a period; None when nothing arrived in it."""
    row = db.execute(_count_query(filters)).one()
    if not row.lead_count and nothing_arrived(db, filters):
        return None
    return _stages(row, _unknown_stages(db, filters, [row]))


def funnel_by(db: Session, filters: Filters, by: GroupBy) -> list[FunnelGroup]:
    """One funnel per course, district or source, to compare them."""
    rows = db.execute(grouped(_count_query(filters), by)).all()
    unknown = _unknown_stages(db, filters, rows)
    return [FunnelGroup(row.key, _stages(row, unknown)) for row in rows]


def _unknown_stages(db: Session, filters: Filters, rows: Sequence[Row[Any]]) -> frozenset[Stage]:
    """Stages whose data are not loaded yet: "nobody got there" would be a guess, not a zero."""
    has_work = any(row.processed_direct for row in rows) or has_answers(db, filters)
    return (frozenset() if has_work else FROM_OPERATORS) | (
        frozenset() if has_voucher_data(db) else FROM_VOUCHER_LIST
    )


def _count_query(filters: Filters) -> Select[Any]:
    conditions = list(CONDITIONS.values())
    counters: list[Label[int]] = []
    for position, stage in enumerate(CONDITIONS):
        reached = or_(*conditions[position:])
        counters.append(func.count().filter(reached).label(f"{stage}_count"))
        counters.append(func.count().filter(conditions[position]).label(f"{stage}_direct"))
    return with_voucher(select(*counters).select_from(Lead)).where(*lead_conditions(filters))


def _stages(row: Row[Any], unknown: frozenset[Stage]) -> Funnel:
    stages: list[StageCount] = []
    for stage in Stage:
        is_known = stage not in unknown
        count = getattr(row, f"{stage}_count") if is_known else None
        direct = getattr(row, f"{stage}_direct") if is_known else None
        step = share(count, stages[-1].count) if stages else None
        stages.append(StageCount(stage, count, direct, step, share(count, row.lead_count)))
    return tuple(stages)
