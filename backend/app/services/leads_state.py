"""Derived lead fields: current status, first response, counters.

They depend only on the lead's events, so they can be rebuilt at any time. Events of operators marked
"not counted in reports" (the owner himself, helper bots) are ignored everywhere.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime
from itertools import groupby
from typing import Any

from sqlalchemy import ColumnElement, select, update
from sqlalchemy.orm import Session

from app.core.chunks import chunked
from app.models import Lead, LeadEvent, Operator
from app.models.enums import EventKind, LeadStatus
from app.services.app_settings import AppSettings, WorkSchedule
from app.services.worktime import work_seconds

DERIVED = (
    "current_status",
    "current_status_at",
    "status_operator_id",
    "first_response_at",
    "first_response_sec",
    "first_response_work_sec",
    "responder_id",
    "events_count",
    "comments_count",
)


@dataclass(frozen=True, slots=True)
class EventFacts:
    """The part of a lead event that matters for derived fields."""

    kind: EventKind
    occurred_at: datetime
    time_estimated: bool
    status_code: LeadStatus | None
    operator_id: int | None
    is_removed: bool


def _current_status(events: Sequence[EventFacts], priority: Sequence[LeadStatus]) -> EventFacts | None:
    """The status reaction that describes the lead now.

    With exact times the latest reaction wins, and of two that were set in the same second the one that stands
    earlier in the agreed order of statuses. Exports of channels do not say when a reaction was set; as soon
    as one time is a guess, that order decides alone. `metrics.operators.work_pairs` has the same rule.
    """
    active = [e for e in events if e.kind == EventKind.REACTION and e.status_code and not e.is_removed]
    if not active:
        return None
    rank = {status: position for position, status in enumerate(priority)}

    def place(event: EventFacts) -> int:
        return rank[LeadStatus(event.status_code or "")]

    if any(e.time_estimated for e in active):
        return min(active, key=lambda e: (place(e), -e.occurred_at.timestamp()))
    return max(active, key=lambda e: (e.occurred_at, -place(e)))


def derive(
    received_at: datetime,
    events: Sequence[EventFacts],
    priority: Sequence[LeadStatus],
    schedule: WorkSchedule,
) -> dict[str, Any]:
    """Derived columns of one lead from its counted events (ordered by time)."""
    status = _current_status(events, priority)
    timed = [e for e in events if not e.time_estimated]
    first = timed[0] if timed else None
    responder = first.operator_id if first else next((e.operator_id for e in events if e.operator_id), None)
    answered_at = max(first.occurred_at, received_at) if first else None
    return {
        "current_status": status.status_code if status else None,
        "current_status_at": status.occurred_at if status else None,
        "status_operator_id": status.operator_id if status else None,
        "first_response_at": answered_at,
        "first_response_sec": int((answered_at - received_at).total_seconds()) if answered_at else None,
        "first_response_work_sec": work_seconds(received_at, answered_at, schedule) if answered_at else None,
        "responder_id": responder,
        "events_count": len(events),
        "comments_count": sum(e.kind == EventKind.COMMENT for e in events),
    }


def refresh_leads(db: Session, settings: AppSettings, lead_ids: Collection[int] | None = None) -> int:
    """Recompute derived fields for the given leads (all when None). Returns how many leads changed."""
    ignored = frozenset(db.scalars(select(Operator.id).where(Operator.counts_in_reports.is_(False))))
    if lead_ids is None:
        lead_ids = db.scalars(select(Lead.id).order_by(Lead.id)).all()
    return sum(_refresh_chunk(db, settings, ids, ignored) for ids in chunked(sorted(lead_ids)))


def _refresh_chunk(db: Session, settings: AppSettings, ids: list[int], ignored: frozenset[int]) -> int:
    in_chunk: ColumnElement[bool] = LeadEvent.lead_id.in_(ids)
    rows = db.execute(
        select(
            LeadEvent.lead_id,
            LeadEvent.kind,
            LeadEvent.occurred_at,
            LeadEvent.time_estimated,
            LeadEvent.status_code,
            LeadEvent.operator_id,
            LeadEvent.removed_at,
        )
        .where(in_chunk)
        .order_by(LeadEvent.lead_id, LeadEvent.occurred_at, LeadEvent.id)
    )
    events = {
        lead_id: [
            EventFacts(kind, at, estimated, status, operator, removed is not None)
            for _, kind, at, estimated, status, operator, removed in group
            if operator not in ignored
        ]
        for lead_id, group in groupby(rows, key=lambda row: row[0])
    }
    columns = [getattr(Lead, name) for name in DERIVED]
    changes = []
    for lead_id, received_at, *current in db.execute(
        select(Lead.id, Lead.received_at, *columns).where(Lead.id.in_(ids))
    ):
        derived = derive(received_at, events.get(lead_id, []), settings.status_map.priority, settings.work)
        if list(derived.values()) != current:
            changes.append({"id": lead_id, **derived})
    if changes:
        db.execute(update(Lead), changes)
    return len(changes)
