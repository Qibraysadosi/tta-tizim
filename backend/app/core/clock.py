"""Time helpers. Rule for the whole code base: store and compute in UTC, show and group by Tashkent days."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

TASHKENT = ZoneInfo("Asia/Tashkent")


def utc_now() -> datetime:
    return datetime.now(UTC)


def to_local(moment: datetime) -> datetime:
    """UTC (or any aware) moment -> Tashkent wall-clock time."""
    if moment.tzinfo is None:
        raise ValueError("naive datetime: attach a timezone before converting")
    return moment.astimezone(TASHKENT)


def local_day(moment: datetime) -> date:
    """Tashkent calendar day of an aware moment."""
    return to_local(moment).date()


def local_today() -> date:
    return local_day(utc_now())


def day_bounds(first: date, last: date) -> tuple[datetime, datetime]:
    """Half-open UTC interval that covers the Tashkent days `first`..`last` (both included)."""
    if last < first:
        raise ValueError("period ends before it starts")
    start = datetime.combine(first, time.min, tzinfo=TASHKENT)
    end = datetime.combine(last + timedelta(days=1), time.min, tzinfo=TASHKENT)
    return start.astimezone(UTC), end.astimezone(UTC)


def from_local(day: date, clock: time) -> datetime:
    """Tashkent wall-clock time -> UTC moment."""
    return datetime.combine(day, clock, tzinfo=TASHKENT).astimezone(UTC)
