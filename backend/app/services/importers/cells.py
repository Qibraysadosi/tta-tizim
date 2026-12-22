"""Cell values of a table: the few types that importers handle, and dates and numbers read out of them."""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from app.services.normalize import normalize_text

Cell = str | int | float | datetime | date | None
Row = tuple[Cell, ...]  # without the empty cells at its end, so an empty row is an empty tuple

_ERROR_VALUES = frozenset({"#N/A", "#REF!", "#VALUE!", "#NAME?", "#DIV/0!", "#NUM!", "#NULL!"})


def _plain(value: object) -> Cell:
    """Reduce whatever a reader returns to the few types that importers handle."""
    if isinstance(value, str):
        text = value.strip()
        return None if not text or text in _ERROR_VALUES else text
    if isinstance(value, bool):
        return str(value).upper()
    if value is None or isinstance(value, int | float | date):
        return value
    if isinstance(value, time):
        return f"{value.hour}:{value.minute:02d}"
    if isinstance(value, timedelta):
        minutes = round(value.total_seconds() / 60)
        return f"{minutes // 60}:{minutes % 60:02d}"
    return str(value)


def plain_row(values: Iterable[object]) -> Row:
    """One row of plain values without the empty cells at its end."""
    cells = [_plain(value) for value in values]
    while cells and cells[-1] is None:
        cells.pop()
    return tuple(cells)


def as_text(value: Cell) -> str:
    """The value as a person sees it in the table: whole numbers without ".0", dates as dd.mm.yyyy."""
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.15g}"
    if isinstance(value, datetime) and value.time() != time.min:
        return value.strftime("%d.%m.%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d.%m.%Y")
    return str(value)


_EXCEL_EPOCH = date(1899, 12, 30)
_DAYS_FROM, _DAYS_TO = 18_264, 73_051  # 1950 … 2099; other numbers are certainly not dates
_DAY_FIRST = re.compile(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4}|\d{2})(?!\d)")
_YEAR_FIRST = re.compile(r"(\d{4})[./-](\d{1,2})[./-](\d{1,2})(?!\d)")
_WORDS = re.compile(r"\d+|[^\W\d_]+")
# January … December in Uzbek, Russian (both transliterated) and English, whole or shortened.
_MONTHS = tuple(
    re.compile(pattern)
    for pattern in (
        r"yan(v(ar\w*)?)?|jan(uary)?",
        r"fev(r(al\w*)?)?|feb(ruary)?",
        r"mar(ta?|ch)?",
        r"apr(el\w*|il)?",
        r"maya?",
        r"iyun\w?\w?|june?",
        r"iyul\w?\w?|july?",
        r"avg(ust\w?)?|aug(ust)?",
        r"sen(t(y?abr\w*)?)?|sept?(ember)?",
        r"okt(y?abr\w*)?|oct(ober)?",
        r"noy(a?br\w*|a)?|nov(ember)?",
        r"dek(abr\w*)?|dec(ember)?",
    )
)
# Words that may stand beside a day in a column header: "1-dekabr (seshanba)", "01.12 пн", "2026 yil".
_DAY_WORDS = re.compile(
    r"dush\w*|sesh\w*|chor\w*|pay\w*|juma|shan\w*|yak\w*|du|se|ch|pa|ju|sh|ya|pn|vt|sr|cht|pt|sb|vs|yil|y|g"
)


def parse_date(value: Cell) -> date | None:
    """Calendar day from a date cell, an Excel day number or text; None when it is not clearly a date.

    Day-month order is assumed, as everywhere in Uzbekistan: 12/25/2026 is refused, not guessed.
    """
    if isinstance(value, datetime):
        return value.date()
    if value is None or isinstance(value, date):
        return value
    if isinstance(value, int | float):
        return _EXCEL_EPOCH + timedelta(days=int(value)) if _DAYS_FROM <= value < _DAYS_TO else None
    text = value.strip()
    if text.isdecimal() and len(text) == 5:
        return parse_date(int(text))
    if match := _YEAR_FIRST.match(text):
        year, month, day = map(int, match.groups())
    elif match := _DAY_FIRST.match(text):
        day, month, year = map(int, match.groups())
    elif named := _named_date(text):
        day, month, year = named
    else:
        return None
    try:
        return date(year + 2000 if year < 100 else year, month, day)
    except ValueError:
        return None


def _month(word: str) -> int | None:
    latin = normalize_text(word)
    return next((number for number, names in enumerate(_MONTHS, start=1) if names.fullmatch(latin)), None)


def names_a_day(title: str) -> bool:
    """True for the title of a column that stands for one day: "1", "01.12", "1-dekabr (seshanba)"."""
    words = _WORDS.findall(title)
    others = [normalize_text(word) for word in words if not word.isdecimal()]
    return len(others) < len(words) and all(_DAY_WORDS.fullmatch(word) or _month(word) for word in others)


def _named_date(text: str) -> tuple[int, int, int] | None:
    """Day, month and year of "1-dekabr 2026-yil", "1 декабря 2026 г.", "Dec 1, 2026"."""
    words = _WORDS.findall(text[:60])
    months = [month for word in words if not word.isdecimal() and (month := _month(word))]
    years = [int(word) for word in words if word.isdecimal() and len(word) == 4]
    days = [int(word) for word in words if word.isdecimal() and len(word) <= 2]
    return (days[0], months[0], years[0]) if len(months) == 1 and years and days else None


_UNIT = r"(?:(?:so['’ʻ`]?m|sum|сум|сўм|uzs|usd|eur|rub|руб|soat|соат|час\w*|ta|та)\.?|[$€₽])"
_NUMBER = re.compile(rf"{_UNIT}?\s*([-−]?)\s*(\d.*?)\s*{_UNIT}?", re.IGNORECASE)
_DIGIT_GAP = re.compile(r"(?<=\d)[\s'’ʻ`](?=\d{3}(?!\d))")
_COMMA_THOUSANDS = re.compile(r"[1-9]\d{0,2}(?:,\d{3})+(?:\.\d+)?")  # 1,234  1,234,567.89
_DOT_THOUSANDS = re.compile(r"[1-9]\d{0,2}(?:(?:\.\d{3}){2,}(?:,\d+)?|\.\d{3},\d+)")  # 1.234.567  1.234,56
_SIMPLE_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
MAX_NUMBER = 40  # characters; also keeps the pattern above from trying forever on a long text


def parse_number(value: Cell) -> Decimal | None:
    """Exact number from a numeric cell or text such as "1 234,56", "12 000 so'm", "$1.50"."""
    if isinstance(value, int | float):
        number = Decimal(str(value))
        return number if number.is_finite() else None
    if not isinstance(value, str) or len(value) > MAX_NUMBER:
        return None
    match = _NUMBER.fullmatch(value.strip())
    if match is None:
        return None
    sign, digits = match.groups()
    digits = _DIGIT_GAP.sub("", digits)
    if _COMMA_THOUSANDS.fullmatch(digits):
        digits = digits.replace(",", "")
    elif _DOT_THOUSANDS.fullmatch(digits):
        digits = digits.replace(".", "").replace(",", ".")
    elif _SIMPLE_NUMBER.fullmatch(digits):
        digits = digits.replace(",", ".")
    else:
        return None
    return Decimal(f"-{digits}" if sign else digits)
