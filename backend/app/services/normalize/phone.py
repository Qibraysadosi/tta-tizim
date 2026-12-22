"""Phone numbers: many spellings in, one E.164 form out (TZ 4.4)."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from app.services.normalize.translit import APOSTROPHES, INVISIBLE

COUNTRY = "998"
# Fewer digits next to a good number are a time, a list position or a lonely "+998", not a second phone.
MIN_DIGITS = 5
_SEPARATORS = re.compile(r"[,;/|\n\r\t]+|\bp:", re.IGNORECASE)
# These separate two numbers only when the text between them is not one complete number.
_WEAK_SEPARATORS = re.compile(r"\s{2,}|(?=\+)")
# Anything that cannot be a part of one phone number: letters, colons, emoji…
_NOT_PHONE = re.compile(r"[^\d+\-.()\s]+")
# A complete number inside a longer text, for "00 111 22 33 00 111 22 44".
_NUMBER = re.compile(r"(?<!\d)(?:998[\s\-.()]*)?\(?\d{2}\)?(?:[\s\-.()]*\d){7}(?!\d)")
# The country code written as one, "+998…" or "998 90…": all nine digits must follow it.
_WITH_COUNTRY = re.compile(r"[\s(]*(?:\+\s*998|998[\s\-.()])")
_EXCEL_FLOAT = re.compile(r"^\s*(\d+)\.0\s*$")
# The letter O typed instead of a zero: "9O", "1OO", "OO 111"; but not in "O'ktam", "Karimov O.", "Otabek".
_LETTER_O = re.compile(
    rf"(?<=\d)[oOоО]+(?![^\W\d_]|[{APOSTROPHES}])|(?<![^\W\d_])(?:[oOоО]+(?=\d)|[oOоО]{{2,}}(?![^\W\d_]))"
)
# Copied contacts bring typographic dashes and invisible marks of the text direction.
_TYPOGRAPHY = str.maketrans({**dict.fromkeys("‐‑‒–—−", "-"), **dict.fromkeys(INVISIBLE)})


@dataclass(frozen=True, slots=True)
class PhoneValue:
    """One number as it was typed and its canonical form (None when the length is wrong)."""

    raw: str
    e164: str | None

    @property
    def is_valid(self) -> bool:
        return self.e164 is not None


def normalize_phone(raw: str) -> str | None:
    """One number -> "+998XXXXXXXXX", or None when it has a wrong number of digits."""
    digits = "".join(str(unicodedata.decimal(char)) for char in raw if char.isdecimal())
    if len(digits) == 12 and digits.startswith(COUNTRY):
        return f"+{digits}"
    # "+998 90 12 34" lacks three digits; without this check it would become the number 99 890 12 34.
    if len(digits) == 9 and not (digits.startswith(COUNTRY) and _WITH_COUNTRY.match(raw)):
        return f"+{COUNTRY}{digits}"
    return None


def split_phones(raw: str | float | None) -> list[PhoneValue]:
    """All numbers of one field, in order and without repetitions; broken ones are kept as they are."""
    if raw is None:
        return []
    text = str(int(raw)) if isinstance(raw, float) and raw.is_integer() else str(raw)
    text = _EXCEL_FLOAT.sub(r"\1", text.translate(_TYPOGRAPHY))
    text = _LETTER_O.sub(lambda match: "0" * len(match[0]), text)
    values = [value for part in _SEPARATORS.split(text) for value in _read_part(part)]
    if any(value.is_valid for value in values):
        values = [value for value in values if value.is_valid or _count_digits(value.raw) >= MIN_DIGITS]
    unique: dict[str, PhoneValue] = {}
    for value in values:
        unique.setdefault(value.e164 or value.raw, value)
    return list(unique.values())


def _read_part(part: str) -> list[PhoneValue]:
    """Numbers of a fragment without separators; words around a good number are ignored."""
    values = [value for piece in _NOT_PHONE.split(part) for value in _read_piece(piece)]
    if values and not any(value.is_valid for value in values):
        return [PhoneValue(part.strip(), None)]
    return values


def _read_piece(piece: str) -> list[PhoneValue]:
    """Numbers of a text that has nothing but digits and phone punctuation."""
    total = _count_digits(piece)
    if not total:
        return []
    if e164 := normalize_phone(piece):
        return [PhoneValue(piece.strip().lstrip(" ).-").rstrip(" (.-+"), e164)]
    parts = [part for part in _WEAK_SEPARATORS.split(piece) if part]
    if len(parts) > 1:
        return [value for part in parts for value in _read_piece(part)]
    numbers = _NUMBER.findall(piece)
    if len(numbers) > 1 and sum(map(_count_digits, numbers)) == total:
        return [value for number in numbers for value in _read_piece(number)]
    return [PhoneValue(piece.strip(), None)]


def _count_digits(text: str) -> int:
    return sum(map(str.isdecimal, text))


def format_phone(e164: str) -> str:
    """ "+998901234567" -> "+998 90 123 45 67"."""
    return f"{e164[:4]} {e164[4:6]} {e164[6:9]} {e164[9:11]} {e164[11:]}"


def mask_phone(e164: str) -> str:
    """ "+998901234567" -> "+998 90 *** ** 67" for people who may not see the whole number."""
    return f"{e164[:4]} {e164[4:6]} *** ** {e164[11:]}"
