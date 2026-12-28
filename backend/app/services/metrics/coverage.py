"""How many leads are in the state voucher system (TZ 4.7). Who is, was decided by services/matching."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any

from sqlalchemy import ColumnElement, Select, String, and_, case, cast, func, not_, select
from sqlalchemy.orm import Session

from app.models import Lead, Match, VoucherCitizen
from app.models.enums import CitizenOrigin, MatchFlag, VoucherStatus
from app.services.metrics.filters import (
    Filters,
    GroupBy,
    GroupKey,
    grouped,
    lead_conditions,
    nothing_arrived,
    share,
)

# For queries joined by `with_voucher`. A citizen who is gone from the latest voucher list does not count.
IN_VOUCHER: ColumnElement[bool] = and_(Match.is_found, VoucherCitizen.is_active)
STUDYING: ColumnElement[bool] = and_(IN_VOUCHER, VoucherCitizen.status_code == VoucherStatus.OQIYAPTI)
FINISHED: ColumnElement[bool] = and_(IN_VOUCHER, VoucherCitizen.status_code == VoucherStatus.TUGATGAN)


def _has_flag(flag: MatchFlag) -> ColumnElement[bool]:
    """The flags are a JSON list; as text it can be searched on both databases."""
    return cast(Match.flags, String).contains(flag, autoescape=True)


_IS_DOUBTFUL, _HAS_OTHERS = _has_flag(MatchFlag.CHECK), _has_flag(MatchFlag.MULTIPLE)
# Found, but the rules are not sure that it is the same person (TZ 4.6).
TO_CHECK: ColumnElement[bool] = and_(IN_VOUCHER, _IS_DOUBTFUL)
# Not that, but several people fitted equally well: which of them it is, the rules cannot tell. Whoever has
# both flags is only counted above, so what is left of the found ones is free of any doubt.
SEVERAL: ColumnElement[bool] = and_(IN_VOUCHER, _HAS_OTHERS, not_(_IS_DOUBTFUL))


@dataclass(frozen=True, slots=True)
class Coverage:
    leads: int
    found: int | None  # leads that are in the voucher system; None: no voucher list was imported yet
    to_check: int | None  # those of the found ones that somebody should look at, see `TO_CHECK`
    several: int | None  # others of them for whom there were several candidates, see `SEVERAL`

    @property
    def found_share(self) -> float | None:
        return share(self.found, self.leads)


@dataclass(frozen=True, slots=True)
class CoverageGroup:
    """Coverage of the leads that share one course, district, source, status or day."""

    key: GroupKey
    coverage: Coverage


def voucher_coverage(db: Session, filters: Filters) -> Coverage | None:
    """Coverage of all leads of the period; None when nothing arrived in it."""
    answers = Counter({row.answer: row.leads for row in db.execute(_count_query(filters))})
    if not answers and nothing_arrived(db, filters):
        return None
    return _coverage(answers, has_voucher_data(db))


def coverage_by(db: Session, filters: Filters, by: GroupBy) -> list[CoverageGroup]:
    """The same per district, course or any other group, in the order of `grouped`."""
    groups: dict[GroupKey, Counter[str]] = {}
    for row in db.execute(grouped(_count_query(filters), by)):
        groups.setdefault(row.key, Counter())[row.answer] = row.leads
    is_known = has_voucher_data(db)
    result = [CoverageGroup(key, _coverage(answers, is_known)) for key, answers in groups.items()]
    return result if by == GroupBy.DAY else sorted(result, key=lambda group: -group.coverage.leads)


def with_voucher(query: Select[Any]) -> Select[Any]:
    """Add to a query over `Lead` its match and the citizen found."""
    return query.outerjoin(Match, Match.lead_id == Lead.id).outerjoin(
        VoucherCitizen, VoucherCitizen.id == Match.citizen_id
    )


def has_voucher_data(db: Session) -> bool:
    """False until the first voucher list is imported: "nobody was found" would be a guess, not a zero.

    Students who are only known from an attendance file are no list: nearly everybody is missing there.
    """
    listed = VoucherCitizen.origin == CitizenOrigin.VOUCHER
    return db.scalar(select(VoucherCitizen.id).where(listed).limit(1)) is not None


def _count_query(filters: Filters) -> Select[Any]:
    """One row per kind of answer: most of the time goes into the flags, so each is looked for only once."""
    answer = case(
        (TO_CHECK, "to_check"),
        (and_(IN_VOUCHER, _HAS_OTHERS), "several"),  # `SEVERAL`: whoever has both flags is in the line above
        (IN_VOUCHER, "certain"),
        else_="not_found",
    )
    query = with_voucher(select(answer.label("answer"), func.count().label("leads")).select_from(Lead))
    return query.where(*lead_conditions(filters)).group_by("answer")


def _coverage(answers: Counter[str], has_vouchers: bool) -> Coverage:
    leads = answers.total()
    if not has_vouchers:
        return Coverage(leads, None, None, None)
    return Coverage(leads, leads - answers["not_found"], answers["to_check"], answers["several"])
