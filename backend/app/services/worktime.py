"""Working-time arithmetic: how much call-centre time lies between two moments (TZ 4.7)."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.core.clock import TASHKENT, to_local
from app.services.app_settings import WorkSchedule

MAX_LOOKBACK_DAYS = 366


def _shift(day: datetime, schedule: WorkSchedule) -> tuple[datetime, datetime] | None:
    """Working interval of a local calendar day, or None on a day off."""
    if day.weekday() not in schedule.days:
        return None
    start = datetime.combine(day.date(), schedule.start, tzinfo=TASHKENT)
    end = datetime.combine(day.date(), schedule.end, tzinfo=TASHKENT)
    return start, end


def _shift_seconds(schedule: WorkSchedule) -> int:
    start = timedelta(hours=schedule.start.hour, minutes=schedule.start.minute, seconds=schedule.start.second)
    end = timedelta(hours=schedule.end.hour, minutes=schedule.end.minute, seconds=schedule.end.second)
    return int((end - start).total_seconds())


def work_seconds(start: datetime, end: datetime, schedule: WorkSchedule) -> int:
    """Seconds of working time in [start, end); zero when `end` is not after `start`."""
    if end <= start:
        return 0
    first, last = to_local(start), to_local(end)
    weeks = max((last.date() - first.date()).days // 7 - 1, 0)
    total = weeks * len(schedule.days) * _shift_seconds(schedule)
    # Full weeks are counted arithmetically; the remaining days are walked one by one.
    cursor = first + timedelta(days=7 * weeks)
    day = cursor
    while day.date() <= last.date():
        shift = _shift(day, schedule)
        if shift:
            overlap = min(shift[1], last) - max(shift[0], cursor)
            total += max(int(overlap.total_seconds()), 0)
        day += timedelta(days=1)
    return total


def neglect_cutoff(now: datetime, hours: float, schedule: WorkSchedule) -> datetime:
    """Latest arrival time for which `hours` of working time have already passed by `now`.

    A lead without any reaction or comment is neglected exactly when it arrived at or before this moment.
    """
    remaining = timedelta(hours=hours)
    moment = to_local(now)
    day = moment
    for _ in range(MAX_LOOKBACK_DAYS):
        shift = _shift(day, schedule)
        if shift:
            end = min(shift[1], moment)
            available = end - shift[0]
            if available >= remaining:
                return (end - remaining).astimezone(now.tzinfo)
            remaining -= max(available, timedelta(0))
        day -= timedelta(days=1)
    return day.astimezone(now.tzinfo)
