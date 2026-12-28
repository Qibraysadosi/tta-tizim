"""Keeps the `matches` table in step with leads, sheet rows and the voucher list (TZ 4.6)."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from functools import partial
from typing import Any

from sqlalchemy import ColumnElement, and_, delete, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.core.chunks import SQL_CHUNK, chunked
from app.core.clock import utc_now
from app.db.bulk import upsert_changed
from app.models import Lead, LeadPhone, Match, SheetEnrollment, VoucherCitizen
from app.models.enums import MatchFlag, MatchRule, ParseState
from app.services.app_settings import MatchingSettings
from app.services.matching.engine import Candidate, Matcher, MatchResult, Subject, rules_version
from app.services.normalize import parse_name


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
    is_full = lead_ids is None and sheet_ids is None
    summary = MatchSummary()
    if not is_full and not lead_ids and not sheet_ids:
        return summary
    matcher = Matcher(_citizens(db), settings)
    version, now = rules_version(settings), utc_now()
    for table, column, load, ids in (
        (Lead, Match.lead_id, _leads, lead_ids),
        (SheetEnrollment, Match.sheet_enrollment_id, _sheet_rows, sheet_ids),
    ):
        for within in _portions(db, table, None if is_full else ids or ()):
            results = {subject.id: matcher.match(subject) for subject in load(db, within)}
            for result in results.values():
                summary.count(result)
            _store(db, column, within(column), results, version, now, summary)
    return summary


# Tells whether an id column has one of the ids of a portion.
_Within = Callable[[InstrumentedAttribute[Any]], ColumnElement[bool]]


def _portions(
    db: Session, table: type[Lead] | type[SheetEnrollment], ids: Collection[int] | None
) -> Iterator[_Within]:
    """The rows with these ids, or all rows, in portions of a few thousand.

    All rows are taken by ranges: writing thousands of ids into every query costs more than the matching.
    """
    if ids is not None:
        for chunk in chunked(sorted(set(ids))):
            yield partial(_is_in, ids=chunk)
        return
    after: int | None = 0
    while after is not None:
        borders = select(table.id).where(table.id > after).order_by(table.id)
        last = db.scalar(borders.offset(SQL_CHUNK - 1).limit(1))
        yield partial(_is_between, after=after, last=last)
        after = last


def _is_in(column: InstrumentedAttribute[Any], *, ids: list[int]) -> ColumnElement[bool]:
    return column.in_(ids)


def _is_between(column: InstrumentedAttribute[Any], *, after: int, last: int | None) -> ColumnElement[bool]:
    return column > after if last is None else and_(column > after, column <= last)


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


def _leads(db: Session, within: _Within) -> Iterator[Subject]:
    phones: defaultdict[int, list[str]] = defaultdict(list)
    phone_query = select(LeadPhone.lead_id, LeadPhone.e164)
    for lead_id, e164 in db.execute(
        phone_query.where(within(LeadPhone.lead_id), LeadPhone.e164.is_not(None))
    ):
        phones[lead_id].append(e164)
    query = select(Lead.id, Lead.raw_name, Lead.course_id, Lead.extra_course_ids)
    recognised = Lead.parse_state != ParseState.UNRECOGNIZED
    for row in db.execute(query.where(within(Lead.id), recognised)):
        yield _subject(row.id, row.raw_name, phones[row.id], row.course_id, row.extra_course_ids)


def _sheet_rows(db: Session, within: _Within) -> Iterator[Subject]:
    query = select(
        SheetEnrollment.id,
        SheetEnrollment.raw_name,
        SheetEnrollment.phones,
        SheetEnrollment.course_id,
        SheetEnrollment.extra_course_ids,
    )
    for row in db.execute(query.where(within(SheetEnrollment.id), SheetEnrollment.is_active)):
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
    is_in_portion: ColumnElement[bool],
    results: dict[int, MatchResult],
    version: str,
    now: datetime,
    summary: MatchSummary,
) -> None:
    """Write the results of one chunk; rows that would stay the same are left alone."""
    rows = [
        {
            column.key: subject_id,
            "citizen_id": result.citizen_id,
            "is_found": result.is_found,
            "rule": result.rule,
            "confidence": result.confidence,
            "flags": list(result.flags),
            "detail": result.detail,
            "rules_version": version,
        }
        for subject_id, result in results.items()
    ]
    if db.get_bind().dialect.name == "postgresql":
        table = Match.metadata.tables[Match.__tablename__]
        new, changed = upsert_changed(db, table, column.key, rows, computed_at=now)
    else:
        new, changed = _compare_and_write(db, column, is_in_portion, rows, now)
    summary.inserted += new
    summary.updated += changed
    known = db.scalars(select(column).where(is_in_portion))
    if gone := [id_ for id_ in known if id_ not in results]:  # people who do not take part any more
        db.execute(delete(Match).where(column.in_(gone)))
        summary.deleted += len(gone)


def _compare_and_write(
    db: Session,
    column: InstrumentedAttribute[int | None],
    is_in_portion: ColumnElement[bool],
    rows: list[dict[str, Any]],
    now: datetime,
) -> tuple[int, int]:
    """`upsert_changed` for SQLite."""
    query = select(Match).where(is_in_portion)
    stored = {getattr(match, column.key): match for match in db.scalars(query)}
    new = changed = 0
    for row in rows:
        match = stored.get(row[column.key])
        if match is None:
            db.add(Match(**row, computed_at=now))
            new += 1
        elif any(getattr(match, name) != value for name, value in row.items()):
            for name, value in row.items():
                setattr(match, name, value)
            match.computed_at = now
            changed += 1
    db.flush()
    return new, changed
