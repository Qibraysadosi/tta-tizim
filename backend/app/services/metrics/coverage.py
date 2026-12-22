"""How many leads are in the state voucher system (TZ 4.7). Who is, was decided by services/matching."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import ColumnElement, Select, and_, func, select
from sqlalchemy.orm import Session

from app.models import Lead, Match, VoucherCitizen
from app.models.enums import VoucherStatus
from app.services.metrics.filters import (
    GROUP_COLUMNS,
    Filters,
    GroupBy,
    GroupKey,
    lead_conditions,
    nothing_arrived,
    share,
)

# For queries joined by `with_voucher`. A citizen who is gone from the latest voucher list does not count.
IN_VOUCHER: ColumnElement[bool] = and_(Match.is_found, VoucherCitizen.is_active)
STUDYING: ColumnElement[bool] = and_(IN_VOUCHER, VoucherCitizen.status_code == VoucherStatus.OQIYAPTI)
FINISHED: ColumnElement[bool] = and_(IN_VOUCHER, VoucherCitizen.status_code == VoucherStatus.TUGATGAN)


@dataclass(frozen=True, slots=True)
class Coverage:
    leads: int
    found: int | None  # leads that are in the voucher system; None: no voucher list was imported yet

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
    row = db.execute(_query(filters, select(func.count().label("leads"), _FOUND))).one()
    if not row.leads and nothing_arrived(db, filters):
        return None
    return Coverage(row.leads, row.found if has_voucher_data(db) else None)


def coverage_by(db: Session, filters: Filters, by: GroupBy) -> list[CoverageGroup]:
    """The same per group, the largest group first."""
    key = GROUP_COLUMNS[by]
    query = _query(filters, select(key.label("key"), func.count().label("leads"), _FOUND)).group_by(key)
    is_known = has_voucher_data(db)
    return [
        CoverageGroup(row.key, Coverage(row.leads, row.found if is_known else None))
        for row in db.execute(query.order_by(func.count().desc(), key.nulls_last()))
    ]


def with_voucher(query: Select[Any]) -> Select[Any]:
    """Add to a query over `Lead` its match and the citizen found."""
    return query.outerjoin(Match, Match.lead_id == Lead.id).outerjoin(
        VoucherCitizen, VoucherCitizen.id == Match.citizen_id
    )


def has_voucher_data(db: Session) -> bool:
    """Without a single citizen "nobody is in the voucher system" would be a guess, not a zero."""
    return db.scalar(select(VoucherCitizen.id).where(VoucherCitizen.is_active).limit(1)) is not None


_FOUND = func.count().filter(IN_VOUCHER).label("found")


def _query(filters: Filters, query: Select[Any]) -> Select[Any]:
    return with_voucher(query.select_from(Lead)).where(*lead_conditions(filters))
