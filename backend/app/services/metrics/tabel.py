"""The monthly attendance sheet of a district, signed by the director (TZ 2.7, 4.10)."""

from __future__ import annotations

from calendar import SATURDAY, monthrange
from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Attendance, VoucherCitizen
from app.services.metrics.exam import OUR_STUDENT, name_order
from app.services.metrics.filters import UNKNOWN


@dataclass(frozen=True, slots=True)
class TabelDay:
    day: date
    is_weekend: bool  # Saturday or Sunday; public holidays are not known here


@dataclass(frozen=True, slots=True)
class TabelRow:
    citizen_id: int
    full_name: str
    hours: tuple[Decimal | None, ...]  # one per day of the month; 0: was absent, None: had no lesson
    total: Decimal


@dataclass(frozen=True, slots=True)
class TabelData:
    """Rows do not depend on each other: some of them can be left out and the others stay right."""

    year: int
    month: int
    days: tuple[TabelDay, ...]  # 28 to 31
    rows: tuple[TabelRow, ...]  # by name


def month_table(db: Session, year: int, month: int, district_ids: Collection[int] = ()) -> TabelData:
    """Students of the chosen districts (0: not recognised) who have attendance in this month.

    Without a choice all districts are taken. The groups and courses of a student are put together: lessons in
    two groups on one day are added up.
    """
    days = [date(year, month, number) for number in range(1, monthrange(year, month)[1] + 1)]
    query = (
        select(VoucherCitizen.id, VoucherCitizen.full_name, Attendance.day, func.sum(Attendance.hours))
        .join(Attendance, Attendance.citizen_id == VoucherCitizen.id)
        .where(OUR_STUDENT, Attendance.day.between(days[0], days[-1]))
        .group_by(VoucherCitizen.id, Attendance.day)
    )
    if district_ids:
        query = query.where(func.coalesce(VoucherCitizen.district_id, UNKNOWN).in_(district_ids))
    attended: defaultdict[tuple[int, str], dict[date, Decimal]] = defaultdict(dict)
    for citizen_id, full_name, day, hours in db.execute(query):
        attended[citizen_id, full_name][day] = hours
    rows = [
        TabelRow(citizen_id, full_name, tuple(map(by_day.get, days)), sum(by_day.values(), Decimal(0)))
        for (citizen_id, full_name), by_day in attended.items()
    ]
    rows.sort(key=lambda row: (name_order(row.full_name), row.citizen_id))
    return TabelData(
        year, month, tuple(TabelDay(day, day.weekday() >= SATURDAY) for day in days), tuple(rows)
    )
