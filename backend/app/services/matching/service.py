"""Keeps the `matches` table in step with leads, sheet rows and the voucher list (TZ 4.6)."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import delete, insert, select, update
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.core.chunks import chunked
from app.core.clock import utc_now
from app.models import Lead, LeadPhone, Match, SheetEnrollment, VoucherCitizen
from app.models.enums import MatchFlag, MatchRule, ParseState
from app.services.app_settings import MatchingSettings
from app.services.matching.engine import Candidate, Matcher, MatchResult, Subject, rules_version
from app.services.normalize import parse_name

# The columns of `matches` that hold an answer, in the order in which `_store` compares them.
_STORED = ("citizen_id", "is_found", "rule", "confidence", "flags", "detail", "rules_version")


@dataclass(slots=True)
class MatchSummary:
    """Result of one recalculation: what the checked people got and how many stored rows had to change."""

    checked: int = 0
    found: int = 0
    rules: Counter[MatchRule] = field(default_factory=Counter)
    flags: Counter[MatchFlag] = field(default_factory=Counter)
    inserted: int = 0
    updated: int = 0
    deleted: int = 0

    def count(self, result: MatchResult) -> None:
        self.checked += 1
        self.found += result.is_found
        if result.rule:
            self.rules[result.rule] += 1
        self.flags.update(result.flags)


def recompute_matches(
    db: Session,
    settings: MatchingSettings,
    *,
    lead_ids: Collection[int] | None = None,
    sheet_ids: Collection[int] | None = None,
) -> MatchSummary:
    """Look everybody up in the voucher list and store the answers (the caller commits).

    Without ids all leads and sheet rows are checked, otherwise only the given ones. Unrecognised cards and
    sheet rows that are gone from the latest upload do not take part and lose the match they may have had.
    Citizens who are gone from the latest voucher list are not there to be found.
    """
    if lead_ids is None and sheet_ids is None:
        lead_ids = db.scalars(select(Lead.id)).all()
        sheet_ids = db.scalars(select(SheetEnrollment.id)).all()
    summary = MatchSummary()
    if not lead_ids and not sheet_ids:
        return summary
    matcher = Matcher(_citizens(db), settings)
    version, now = rules_version(settings), utc_now()
    for column, load, ids in (
        (Match.lead_id, _leads, lead_ids),
        (Match.sheet_enrollment_id, _sheet_rows, sheet_ids),
    ):
        for chunk in chunked(sorted(set(ids or ()))):
            results = {subject.id: matcher.match(subject) for subject in load(db, chunk)}
            for result in results.values():
                summary.count(result)
            _store(db, column, chunk, results, version, now, summary)
    return summary


def _citizens(db: Session) -> Iterator[Candidate]:
    query = select(
        VoucherCitizen.id,
        VoucherCitizen.raw_name,
        VoucherCitizen.phones,
        VoucherCitizen.course_id,
        VoucherCitizen.added_on,
        VoucherCitizen.voucher_on,
        VoucherCitizen.is_ours,
    )
    for row in db.execute(query.where(VoucherCitizen.is_active)):
        yield Candidate(
            id=row.id,
            name=parse_name(row.raw_name),
            phones=frozenset(row.phones),
            course_id=row.course_id,
            added_on=row.added_on,
            voucher_on=row.voucher_on,
            is_ours=row.is_ours,
        )


def _leads(db: Session, ids: list[int]) -> Iterator[Subject]:
    phones: defaultdict[int, list[str]] = defaultdict(list)
    phone_query = select(LeadPhone.lead_id, LeadPhone.e164)
    for lead_id, e164 in db.execute(
        phone_query.where(LeadPhone.lead_id.in_(ids), LeadPhone.e164.is_not(None))
    ):
        phones[lead_id].append(e164)
    query = select(Lead.id, Lead.raw_name, Lead.course_id, Lead.extra_course_ids)
    recognised = Lead.parse_state != ParseState.UNRECOGNIZED
    for row in db.execute(query.where(Lead.id.in_(ids), recognised)):
        yield _subject(row.id, row.raw_name, phones[row.id], row.course_id, row.extra_course_ids)


def _sheet_rows(db: Session, ids: list[int]) -> Iterator[Subject]:
    query = select(
        SheetEnrollment.id,
        SheetEnrollment.raw_name,
        SheetEnrollment.phones,
        SheetEnrollment.course_id,
        SheetEnrollment.extra_course_ids,
    )
    for row in db.execute(query.where(SheetEnrollment.id.in_(ids), SheetEnrollment.is_active)):
        yield _subject(row.id, row.raw_name, row.phones, row.course_id, row.extra_course_ids)


def _subject(
    id_: int, raw_name: str, phones: Iterable[str], course_id: int | None, extra_course_ids: Iterable[int]
) -> Subject:
    """The raw name is parsed again: that is cheap and always follows the current cleaning rules."""
    courses = frozenset(extra_course_ids) | ({course_id} if course_id is not None else set())
    return Subject(id_, parse_name(raw_name), frozenset(phones), courses)


def _store(
    db: Session,
    column: InstrumentedAttribute[int | None],
    ids: list[int],
    results: dict[int, MatchResult],
    version: str,
    now: datetime,
    summary: MatchSummary,
) -> None:
    """Write the results of one chunk; rows that would stay the same are left alone."""
    query = select(column, Match.id, *(getattr(Match, name) for name in _STORED))
    stored = {subject: (id_, values) for subject, id_, *values in db.execute(query.where(column.in_(ids)))}
    new: list[dict[str, Any]] = []
    changed: list[dict[str, Any]] = []
    for subject_id, result in results.items():
        values = [
            result.citizen_id,
            result.is_found,
            result.rule,
            result.confidence,
            list(result.flags),
            result.detail,
            version,
        ]
        match_id, before = stored.pop(subject_id, (None, None))
        if values == before:
            continue
        row = dict(zip(_STORED, values, strict=True), computed_at=now)
        if match_id is None:
            new.append({column.key: subject_id, **row})
        else:
            changed.append({"id": match_id, **row})
    if new:
        db.execute(insert(Match), new)
    if changed:
        db.execute(update(Match), changed)
    if stored:  # answers about people who do not take part any more
        db.execute(delete(Match).where(Match.id.in_([match_id for match_id, _ in stored.values()])))
    summary.inserted += len(new)
    summary.updated += len(changed)
    summary.deleted += len(stored)
