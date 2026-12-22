"""Repeated applications of one person (TZ 4.5).

Leads are never merged: a later lead points to the first one through `duplicate_of_id`. Two leads belong
to one person when their primary phones are equal, or when the name key is equal and any phone is shared.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.chunks import chunked
from app.models import Lead, LeadPhone


@dataclass(slots=True)
class LeadIdentity:
    id: int
    name_key: str
    duplicate_of_id: int | None
    primary: str | None = None
    phones: list[str] = field(default_factory=list)


def find_originals(leads: Iterable[LeadIdentity]) -> dict[int, int | None]:
    """Map every lead id to the first lead of the same person (None for first leads).

    `leads` must be ordered by arrival time.
    """
    order: dict[int, int] = {}
    by_primary: dict[str, int] = {}
    by_name_and_phone: dict[tuple[str, str], int] = {}
    result: dict[int, int | None] = {}
    for position, lead in enumerate(leads):
        order[lead.id] = position
        candidates = [by_primary.get(lead.primary)] if lead.primary else []
        if lead.name_key:
            candidates += [by_name_and_phone.get((lead.name_key, phone)) for phone in lead.phones]
        original = min((c for c in candidates if c is not None), key=order.__getitem__, default=None)
        result[lead.id] = original
        root = original if original is not None else lead.id
        if lead.primary:
            by_primary.setdefault(lead.primary, root)
        if lead.name_key:
            for phone in lead.phones:
                by_name_and_phone.setdefault((lead.name_key, phone), root)
    return result


def link_duplicates(db: Session, lead_ids: Collection[int] | None = None) -> int:
    """Recompute `duplicate_of_id`; with `lead_ids` only the leads connected to them by shared phones.

    Returns the number of changed leads.
    """
    scope = None if lead_ids is None else _connected(db, set(lead_ids))
    leads = _load(db, scope)
    originals = find_originals(leads)
    changes = [
        {"id": lead.id, "duplicate_of_id": originals[lead.id]}
        for lead in leads
        if originals[lead.id] != lead.duplicate_of_id
    ]
    if changes:
        db.execute(update(Lead), changes)
    return len(changes)


def _connected(db: Session, lead_ids: set[int]) -> set[int]:
    """All leads reachable from `lead_ids` through equal phone numbers or through links made earlier.

    Old links matter when a phone was corrected: the leads that pointed here must be judged again.
    """
    known, frontier = set(lead_ids), set(lead_ids)
    while frontier:
        phones: set[str] = set()
        neighbours: set[int] = set()
        for ids in chunked(frontier):
            links = select(Lead.id, Lead.duplicate_of_id).where(
                Lead.id.in_(ids) | Lead.duplicate_of_id.in_(ids)
            )
            neighbours.update(lead_id for row in db.execute(links) for lead_id in row if lead_id is not None)
            query = select(LeadPhone.e164).where(LeadPhone.lead_id.in_(ids), LeadPhone.e164.is_not(None))
            phones.update(phone for phone in db.scalars(query) if phone)
        for numbers in chunked(phones):
            neighbours.update(db.scalars(select(LeadPhone.lead_id).where(LeadPhone.e164.in_(numbers))))
        frontier = neighbours - known
        known |= frontier
    return known


def _load(db: Session, scope: set[int] | None) -> list[LeadIdentity]:
    lead_query = select(Lead.id, Lead.name_key, Lead.duplicate_of_id, Lead.received_at)
    phone_query = select(LeadPhone.lead_id, LeadPhone.e164, LeadPhone.is_primary).where(
        LeadPhone.e164.is_not(None)
    )
    if scope is None:
        lead_rows = db.execute(lead_query).all()
        phone_rows = db.execute(phone_query).all()
    else:
        lead_rows = [row for ids in chunked(scope) for row in db.execute(lead_query.where(Lead.id.in_(ids)))]
        phone_rows = [
            row for ids in chunked(scope) for row in db.execute(phone_query.where(LeadPhone.lead_id.in_(ids)))
        ]
    phones: defaultdict[int, list[str]] = defaultdict(list)
    primary: dict[int, str] = {}
    for lead_id, e164, is_primary in phone_rows:
        phones[lead_id].append(e164)
        if is_primary:
            primary[lead_id] = e164
    lead_rows = sorted(lead_rows, key=lambda row: (row.received_at, row.id))
    return [
        LeadIdentity(row.id, row.name_key, row.duplicate_of_id, primary.get(row.id), phones[row.id])
        for row in lead_rows
    ]
