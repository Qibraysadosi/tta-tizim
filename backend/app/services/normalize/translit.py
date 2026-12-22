"""Reading Uzbek text in any of its alphabets as one Latin form."""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

# Every mark people type for the letters o' and g' and for the glottal stop.
APOSTROPHES = "'ʻʼ‘’`´′ʹˈ"
# Marks of the text direction and of line breaking that come along with copied text.
INVISIBLE = (
    "\u00ad\u200b\u200c\u200d\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2060\u2066\u2067\u2068\u2069\ufeff"
)
_MARKS = str.maketrans({**dict.fromkeys(APOSTROPHES, "'"), **dict.fromkeys(INVISIBLE)})
# Decorative alphabets of social network profiles.
_STYLED = re.compile("[\uff01-\uff5e\U0001d400-\U0001d7ff]+")

_LETTERS = {
    "а": "a", "б": "b", "в": "v", "г": "g", "ғ": "g'", "д": "d", "е": "e", "ё": "yo", "ж": "j", "з": "z",
    "и": "i", "й": "y", "к": "k", "қ": "q", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
    "с": "s", "т": "t", "у": "u", "ў": "o'", "ф": "f", "х": "x", "ҳ": "h", "ц": "ts", "ч": "ch", "ш": "sh",
    "щ": "sh", "ъ": "'", "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    # Karakalpak, Kazakh and Tajik letters that occur in names.
    "ә": "a", "ө": "o'", "ү": "u", "ұ": "u", "ң": "ng", "і": "i", "һ": "h", "ӣ": "i", "ӯ": "o'", "ҷ": "j",
    # The renewed Latin alphabet, Turkish keyboards and what a long press on "o" or "g" offers.
    "ö": "o'", "ò": "o'", "ó": "o'", "ô": "o'", "õ": "o'", "ō": "o'", "ğ": "g'", "ǵ": "g'", "ġ": "g'",
    "ş": "sh", "š": "sh", "ç": "ch", "č": "ch", "ñ": "ng", "ń": "ng", "ı": "i", "ə": "a",
}  # fmt: skip
_YE_AFTER = frozenset("аеёиоуўэюяыъь")


@lru_cache(maxsize=100_000)
def to_latin(text: str) -> str:
    """Any Uzbek alphabet -> the common Latin spelling; the case is kept, every apostrophe becomes plain."""
    if text.isascii():
        return text.replace("`", "'")
    text = unicodedata.normalize("NFC", text).translate(_MARKS)
    text = _STYLED.sub(lambda match: unicodedata.normalize("NFKC", match[0]), text)
    padded = f" {text} "
    return "".join(map(_letter, padded, padded[1:], padded[2:]))


def _letter(before: str, char: str, after: str) -> str:
    """One character in Latin, read together with its neighbours."""
    lower = char.lower()
    latin = _LETTERS.get(lower)
    if lower == "е" and (not before.isalpha() or before.lower() in _YE_AFTER):
        latin = "ye"
    elif lower == "ҳ" and before.lower() == "с":  # "Исҳоқ" is "Is'hoq": two sounds, not "sh"
        latin = "'h"
    elif lower == "с" and after in "hH":  # "Сhilonzor" begins with a Cyrillic letter that only looks right
        latin = "c"
    elif lower == "c" and after.lower() in _LETTERS:  # and "Cардор" with a Latin one
        latin = "s"
    if latin is None:
        return _without_accent(char)
    if not char.isupper():
        return latin
    neighbour = after if after.isalpha() else before
    return latin.upper() if neighbour.isupper() else latin.capitalize()


def _without_accent(char: str) -> str:
    """ "á" -> "a"; stress marks disappear, letters of unknown alphabets stay."""
    if unicodedata.combining(char):
        return ""
    base = unicodedata.normalize("NFD", char)[0]
    return base if base.isascii() else char
