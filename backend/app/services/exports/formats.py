"""Numbers, money, time and dates as text for PDF and Word, exactly as the panel shows them (TZ 4.15).

The rules are those of frontend/src/lib/format.ts. None always means "cannot be told" and gives a dash.
Excel gets real numbers with a number format instead, see `excel.py`.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from app.core.clock import to_local
from app.services.exports import texts as t
from app.services.normalize import format_phone

_WHOLE_NUMBER = re.compile(r"\+998\d{9}")
NBSP = "\u00a0"  # a number and its unit must stay on one line


def number(value: float | Decimal | None, decimals: int = 0) -> str:
    """1234.5 -> "1 234,5": not more than `decimals` places, without zeros at the end."""
    if value is None:
        return t.DASH
    rounded = _round(value, decimals)
    whole, _point, fraction = f"{abs(rounded):,f}".partition(".")
    fraction = fraction.rstrip("0")
    sign = "−" if rounded < 0 else ""
    return sign + whole.replace(",", NBSP) + (f",{fraction}" if fraction else "")


def percent(share: float | None) -> str:
    """0.375 -> "37,5%". Rounding never hides the last exceptions: 2 999 of 3 000 is "99,9%", not "100%"."""
    if share is None:
        return t.DASH
    if 0 < share < 0.0005:
        return "<0,1%"
    if 0.9995 <= share < 1:
        return "99,9%"
    return f"{number(share * 100, 1)}%"


def currency_sign(currency: str) -> str:
    return t.CURRENCIES.get(currency, currency)


def money(amount: Decimal | None, currency: str) -> str:
    """12400 UZS -> "12 400 so'm", 12.5 USD -> "12,50 $"."""
    if amount is None:
        return t.DASH
    text = number(amount, 0 if currency == "UZS" else 2)
    if text[-2:-1] == ",":  # one digit after the comma: cents always have two
        text += "0"
    return f"{text}{NBSP}{currency_sign(currency)}".rstrip()


def duration(seconds: float | None) -> str:
    """The two largest units: "45 daqiqa", "2 soat 15 daqiqa", "3 kun 4 soat"."""
    if seconds is None:
        return t.DASH
    minutes = int(_round(seconds / 60))
    if minutes < 1:
        return t.UNDER_A_MINUTE
    if minutes < 24 * 60:
        large, small = divmod(minutes, 60)
        units = (t.HOUR, t.MINUTE)
    else:
        large, small = divmod(int(_round(minutes / 60)), 24)
        units = (t.DAY_UNIT, t.HOUR)
    parts = zip((large, small), units, strict=True)
    return " ".join(f"{count}{NBSP}{unit}" for count, unit in parts if count)


def month(year: int, number: int) -> str:
    """ "2026-yil dekabr"."""
    return t.MONTH.format(year=year, month=t.MONTHS[number - 1])


def day(value: date) -> str:
    """ "22-dekabr"."""
    return t.DAY.format(day=value.day, month=t.MONTHS[value.month - 1])


def weekday(value: date) -> str:
    return t.WEEKDAYS[value.weekday()]


def short_period(first: date, last: date) -> str:
    """ "22-dekabr", "14–20-dekabr", "28-noyabr – 4-dekabr"."""
    if first == last:
        return day(first)
    if (first.year, first.month) == (last.year, last.month):
        return f"{first.day}–{day(last)}"
    return f"{day(first)} – {day(last)}"


def period(first: date, last: date) -> str:
    """ "2026-yil 14–20-dekabr", "2025-yil 28-dekabr – 2026-yil 3-yanvar"."""
    start, end = t.YEAR.format(year=first.year), t.YEAR.format(year=last.year)
    if first.year != last.year:
        return f"{start} {day(first)} – {end} {day(last)}"
    return f"{start} {short_period(first, last)}"


def numeric_day(value: date) -> str:
    """ "22.12.2026"."""
    return f"{value:%d.%m.%Y}"


def moment(value: datetime | None) -> str:
    """A moment on the clock of Tashkent: "22.12.2026 18:05"."""
    return t.DASH if value is None else f"{to_local(value):%d.%m.%Y %H:%M}"


def phones(numbers: Iterable[str]) -> str:
    """ "+998 00 123 45 67, +998 00 765 43 21". What is masked, or was written in place of a number, stays."""
    return ", ".join(format_phone(n) if _WHOLE_NUMBER.fullmatch(n) else n for n in numbers) or t.DASH


def _round(value: float | Decimal, decimals: int = 0) -> Decimal:
    """Half up, like the panel: the rounding of Python would turn 6.25 into 6.2."""
    return Decimal(value).quantize(Decimal(1).scaleb(-decimals), ROUND_HALF_UP)
