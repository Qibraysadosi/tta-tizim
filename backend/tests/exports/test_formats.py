"""Numbers and dates as text. The examples are those of the panel (frontend/src/lib/format.test.ts)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.services.exports import formats


def plain(text: str) -> str:
    """Numbers are kept together by non-breaking spaces; ordinary ones are easier to read in a test."""
    return text.replace(formats.NBSP, " ")


@pytest.mark.parametrize(
    ("value", "decimals", "text"),
    [
        (0, 0, "0"),
        (999, 0, "999"),
        (1284, 0, "1 284"),
        (1234567, 0, "1 234 567"),
        (-1284, 0, "−1 284"),
        (12.5, 0, "13"),
        (1234.56, 1, "1 234,6"),
        (3.04, 1, "3"),
        (-0.04, 1, "0"),
        (Decimal("6.50"), 2, "6,5"),
        (Decimal("4.00"), 2, "4"),
        (100, 2, "100"),
        (None, 0, "—"),
    ],
)
def test_number(value: float | Decimal | None, decimals: int, text: str) -> None:
    assert plain(formats.number(value, decimals)) == text


@pytest.mark.parametrize(
    ("share", "text"),
    [
        (0, "0%"),
        (0.375, "37,5%"),
        (0.0625, "6,3%"),
        (0.4, "40%"),
        (1, "100%"),
        (1.25, "125%"),
        (-0.12, "−12%"),
        (2999 / 3000, "99,9%"),
        (1 / 3000, "<0,1%"),
        (None, "—"),
    ],
)
def test_percent(share: float | None, text: str) -> None:
    assert formats.percent(share) == text


@pytest.mark.parametrize(
    ("amount", "currency", "text"),
    [
        ("12400", "UZS", "12 400 so'm"),
        ("12400.6", "UZS", "12 401 so'm"),
        ("12.5", "USD", "12,50 $"),
        ("1234.56", "USD", "1 234,56 $"),
        ("12", "USD", "12 $"),
        ("5", "KZT", "5 KZT"),
        ("5", "", "5"),
        (None, "USD", "—"),
    ],
)
def test_money(amount: str | None, currency: str, text: str) -> None:
    assert plain(formats.money(None if amount is None else Decimal(amount), currency)) == text


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        (0, "1 daqiqadan kam"),
        (29, "1 daqiqadan kam"),
        (45 * 60, "45 daqiqa"),
        (3599, "1 soat"),
        (8_100, "2 soat 15 daqiqa"),
        (86_399, "1 kun"),
        (27 * 3600, "1 kun 3 soat"),
        (48 * 3600, "2 kun"),
        (None, "—"),
    ],
)
def test_duration(seconds: float | None, text: str) -> None:
    assert plain(formats.duration(seconds)) == text


@pytest.mark.parametrize(
    ("first", "last", "text"),
    [
        (date(2026, 12, 22), date(2026, 12, 22), "2026-yil 22-dekabr"),
        (date(2026, 12, 14), date(2026, 12, 20), "2026-yil 14–20-dekabr"),
        (date(2026, 11, 28), date(2026, 12, 4), "2026-yil 28-noyabr – 4-dekabr"),
        (date(2025, 12, 28), date(2026, 1, 3), "2025-yil 28-dekabr – 2026-yil 3-yanvar"),
        (date(2025, 12, 1), date(2026, 12, 1), "2025-yil 1-dekabr – 2026-yil 1-dekabr"),
    ],
)
def test_period(first: date, last: date, text: str) -> None:
    assert formats.period(first, last) == text


def test_every_month_and_weekday_has_its_name() -> None:
    assert [formats.month(2026, number) for number in range(1, 13)] == [
        f"2026-yil {name}"
        for name in (
            *("yanvar", "fevral", "mart", "aprel", "may", "iyun"),
            *("iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"),
        )
    ]
    week = [date(2026, 12, day) for day in range(7, 14)]  # begins on a Monday
    names = "dushanba seshanba chorshanba payshanba juma shanba yakshanba"
    assert [formats.weekday(day) for day in week] == names.split()


def test_moments_are_shown_in_tashkent_time() -> None:
    assert formats.moment(datetime(2026, 12, 21, 19, 30, tzinfo=UTC)) == "22.12.2026 00:30"
    assert formats.moment(None) == "—"
