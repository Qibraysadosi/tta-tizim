from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from itertools import pairwise

import pytest

from app.core.clock import TASHKENT
from app.services.app_settings import WorkSchedule
from app.services.worktime import neglect_cutoff, work_seconds

SCHEDULE = WorkSchedule()  # Monday-Saturday 09:00-18:00
HOUR = 3600


def at(day: int, clock: str) -> datetime:
    """December 2026 in Tashkent; the 21st is a Monday, the 27th a Sunday."""
    hours, minutes = map(int, clock.split(":"))
    return datetime(2026, 12, day, hours, minutes, tzinfo=TASHKENT).astimezone(UTC)


@pytest.mark.parametrize(
    ("start", "end", "hours"),
    [
        (at(22, "10:00"), at(22, "12:30"), 2.5),
        (at(22, "07:00"), at(22, "09:30"), 0.5),  # before opening
        (at(22, "17:30"), at(22, "23:00"), 0.5),  # after closing
        (at(22, "20:00"), at(22, "23:00"), 0),
        (at(22, "17:00"), at(23, "10:00"), 2),  # over a night
        (at(26, "17:00"), at(28, "10:00"), 2),  # Saturday evening to Monday morning
        (at(27, "08:00"), at(27, "20:00"), 0),  # Sunday
        (at(21, "09:00"), at(28, "09:00"), 54),  # exactly one week
        (at(1, "09:00"), at(31, "18:00"), 27 * 9),  # a whole month: 27 working days
        (at(22, "12:00"), at(22, "12:00"), 0),
        (at(23, "12:00"), at(22, "12:00"), 0),  # reversed
    ],
)
def test_work_seconds(start: datetime, end: datetime, hours: float) -> None:
    assert work_seconds(start, end, SCHEDULE) == hours * HOUR


def test_long_spans_equal_the_sum_of_their_days() -> None:
    start = at(1, "13:17")
    moments = [start + timedelta(days=n) for n in range(60)]
    daily = sum(work_seconds(a, b, SCHEDULE) for a, b in pairwise(moments))
    assert work_seconds(moments[0], moments[-1], SCHEDULE) == daily


@pytest.mark.parametrize(
    ("now", "cutoff"),
    [
        (at(22, "15:00"), at(22, "12:00")),
        (at(22, "10:00"), at(21, "16:00")),  # one hour today, two hours yesterday
        (at(22, "22:00"), at(22, "15:00")),  # after closing the clock stands still
        (at(28, "10:00"), at(26, "16:00")),  # Monday morning looks back over Sunday
        (at(27, "12:00"), at(26, "15:00")),
    ],
)
def test_neglect_cutoff(now: datetime, cutoff: datetime) -> None:
    assert neglect_cutoff(now, 3, SCHEDULE) == cutoff
    assert work_seconds(cutoff, now, SCHEDULE) == 3 * HOUR
    assert work_seconds(cutoff + timedelta(minutes=1), now, SCHEDULE) < 3 * HOUR


def test_custom_schedule() -> None:
    weekend = WorkSchedule(days=[5, 6], start=time(10), end=time(14))
    assert work_seconds(at(25, "09:00"), at(28, "09:00"), weekend) == 8 * HOUR
    assert date(2026, 12, 26).weekday() == 5
