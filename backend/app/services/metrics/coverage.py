"""How many leads are in the state voucher system (TZ 4.7). Who is, was decided by services/matching."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import ColumnElement, Row, Select, String, and_, cast, func, select
from sqlalchemy.orm import Session

from app.models import Lead, Match, VoucherCitizen
from app.models.enums import MatchFlag, VoucherStatus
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
# Found, but the rules are not sure that it is the same person (TZ 4.6). The flags are a JSON list; as text
# it can be searched on both databases.
TO_CHECK: ColumnElement[bool] = and_(
    IN_VOUCHER, cast(Match.flags, String).contains(MatchFlag.CHECK, autoescape=True)
)


@dataclass(frozen=True, slots=True)
class Coverage:
    leads: int
    found: int | None  # leads that are in the voucher system; None: no voucher list was imported yet
    to_check: int | None  # those of the found ones that somebody should look at, see `TO_CHECK`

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
    row = db.execute(_count_query(filters)).one()
    if not row.leads and nothing_arrived(db, filters):
        return None
    return _coverage(row, has_voucher_data(db))


def coverage_by(db: Session, filters: Filters, by: GroupBy) -> list[CoverageGroup]:
    """The same per district, course or any other group."""
    is_known = has_voucher_data(db)
    return [
        CoverageGroup(row.key, _coverage(row, is_known))
        for row in db.execute(grouped(_count_query(filters), by))
    ]


def with_voucher(query: Select[Any]) -> Select[Any]:
    """Add to a query over `Lead` its match and the citizen found."""
    return query.outerjoin(Match, Match.lead_id == Lead.id).outerjoin(
        VoucherCitizen, VoucherCitizen.id == Match.citizen_id
    )


def has_voucher_data(db: Session) -> bool:
    """False until the first voucher list is imported: "nobody was found" would be a guess, not a zero."""
    return db.scalar(select(VoucherCitizen.id).limit(1)) is not None


def _count_query(filters: Filters) -> Select[Any]:
    counters = (
        func.count().label("leads"),
        func.count().filter(IN_VOUCHER).label("found"),
        func.count().filter(TO_CHECK).label("to_check"),
    )
    return with_voucher(select(*counters).select_from(Lead)).where(*lead_conditions(filters))


def _coverage(row: Row[Any], has_vouchers: bool) -> Coverage:
    return Coverage(row.leads, row.found, row.to_check) if has_vouchers else Coverage(row.leads, None, None)
