"""Personal names: cleaning, splitting into parts and comparing (TZ 4.4).

Leads write their names in any order and alphabet, the state system writes "Familiya Ism Otasining ismi".
`parse_name` brings both to the same parts, `key` compares them exactly, `name_similarity` tolerates one slip.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache

from app.models.enums import NameLevel
from app.services.normalize.translit import to_latin

_NOT_NAME = re.compile(r"[^A-Za-z' \-]+")
_NOT_COMPARED = re.compile(r"[^a-z0-9]+")
_REPEATED = re.compile(r"(.)\1+")
_SAME_SOUND = (("zh", "j"), ("dj", "j"), ("kh", "h"), ("gh", "g"), ("ye", "e"), ("x", "h"), ("w", "v"))

SON, DAUGHTER = "o'g'li", "qizi"
_SON = re.compile(r"[ou]gl[iyu]|ul[iy]")
_DAUGHTER = re.compile(r"[qk][iy]z[iy]")
_GLUED = re.compile(r"(?P<father>[a-z'\-]{3,}?)-?(?:(?P<son>[ou]'?g'?l[iyu])|[qk][iy]z[iy])", re.IGNORECASE)
_PATRONYMIC = re.compile(r"(?P<father>[a-z]{2,}?)(?:ye|[eo])v(?:ich|na)")
# The endings are followed by the most common Korean surnames, which have none.
_SURNAME = re.compile(r"[a-z]{2,}(?:[oe]va?|skiy|skaya|enko|gay)|kim|pak|li|tsoy|xan|xvan|ten|yun|shin|nam")
# A Tajik surname, "Sultonzoda", but also the first names Shahzoda and Parizoda.
_MAYBE_SURNAME = re.compile(r"[a-z]{3,}z[oa]da")
# Second halves of first names that people write separately: "Dilnoza xon", "Sardor bek".
_NAME_ENDINGS = frozenset({"xon", "jon", "bek", "boy"})
# Not names: polite words, field labels, initials that take two letters in Latin ("Sh.", "Yu.").
_NOISE = frozenset(
    """opa aka uka opajon akajon singlim qizim oglim onam xonim janob men mening menya zovut uchun assalom
    assalomu alaykum ism ismi ismim imya familiya familiyam fio fish yosh yoshda yoshman yil let goda tel
    telefon nomer nomerim raqam raqamim kurs kursi kursga test sinov nomalum yoq
    sh ch ts yu ya yo ye""".split()  # noqa: SIM905
)
_CAMEL_CASE = re.compile(r"(?<=[a-z]{2})(?=[A-Z][a-z]{2})")

EXACT = 1.0
RUSSIAN_FORM = 0.94
OTHER_FATHER = 0.93
ONE_SLIP = 0.92
WEAK_SLIP = 0.89
DIFFERENT = 0.6
SAME_FATHER_BONUS = 0.02

# From here on: folded words, where o = u, y = i, x = h.
_VOWELS = frozenset("aeiu")
_CLOSE_CONSONANTS = frozenset(map(frozenset, ("bp", "pf", "vf", "dt", "zs", "gk", "mn", "jz")))
_PET_SUFFIXES = ("huja", "hun", "jun", "bek", "bui", "ui", "gul", "bunu", "idin")
# Russian spelling: a for o, k for q, g for h, a soft l ("Kurbanov", "Gasanov", "Mavlyanov").
_RUSSIAN = str.maketrans("uehq", "aagk")


NameWords = tuple[str, str]  # comparison forms of surname and first name


@dataclass(frozen=True, slots=True)
class ParsedName:
    """A name split into its parts. The `*_key` values are folded forms that are only good for comparing."""

    raw: str
    full_name: str
    last: str | None
    first: str | None
    middle: str | None
    key: str
    first_key: str
    last_key: str
    middle_key: str
    level: NameLevel

    @property
    def has_surname(self) -> bool:
        return self.level in (NameLevel.FIRST_LAST, NameLevel.FULL)


@lru_cache(maxsize=100_000)
def fold_word(word: str) -> str:
    """Comparison form of one word: spellings that people constantly mix up become equal.

    x = h, o' = o = u, g' = g, i = y, ye = e, doubled = single letter, any alphabet.
    """
    text = _NOT_COMPARED.sub("", to_latin(word).lower())
    while (folded := _fold_once(text)) != text:
        text = folded
    return text


def _fold_once(text: str) -> str:
    text = _REPEATED.sub(r"\1", text)
    for old, new in _SAME_SOUND:
        text = text.replace(old, new)
    return _REPEATED.sub(r"\1", text.replace("o", "u").replace("y", "i"))


@lru_cache(maxsize=50_000)
def parse_name(raw: str | None) -> ParsedName:
    """Split a name into surname, first name and patronymic, whatever the order and alphabet."""
    raw = " ".join((raw or "").split())
    last, first, middle = _assign(*_take_patronymic(_words(raw)))
    first_key, last_key = fold_word(first or ""), fold_word(last or "")
    return ParsedName(
        raw=raw,
        full_name=" ".join(part for part in (last, first, middle) if part),
        last=last,
        first=first,
        middle=middle,
        key=" ".join(sorted(part for part in (last_key, first_key) if part)),
        first_key=first_key,
        last_key=last_key,
        middle_key=_father_key(middle or ""),
        level=_level(last, first, middle),
    )


def _words(raw: str) -> list[str]:
    """Latin words of the name with regular capitals; digits, emoji, initials and filler words are dropped."""
    words: list[str] = []
    after_initial = False
    for text in raw.split():
        for word in _latin_words(text):
            plain = _plain(word)
            if plain in _NAME_ENDINGS and words and not _looks_like_surname(words[-1]):
                words[-1] += plain
            elif after_initial and _child_label(word):
                pass  # "Karimova Dilnoza A. qizi": the word before "qizi" is not the father's name
            elif len(plain) > 1 and plain not in _NOISE:
                words.append(word)
            after_initial = len(plain) == 1
    return words


# The same few thousand words make up all names, so what is known about a word is remembered.
_remember = lru_cache(maxsize=50_000)


@_remember
def _latin_words(text: str) -> tuple[str, ...]:
    """What stands between two spaces: usually one word, but also "DilnozaKarimova" or "Vali(aka)"."""
    parts = _CAMEL_CASE.sub(" ", _NOT_NAME.sub(" ", to_latin(text))).split()
    return tuple("-".join(half.capitalize() for half in part.strip("'-").split("-")) for part in parts)


@_remember
def _plain(word: str) -> str:
    return word.lower().replace("'", "").replace("-", "")


def _take_patronymic(words: list[str]) -> tuple[list[str], str | None, int | None]:
    """Remove the father's name. Returns the other words, the patronymic and the place it stood at."""
    for i, word in enumerate(words):
        if label := _child_label(word):
            if i == 0:  # the father's name itself is missing
                return [other for other in words if not _child_label(other)], None, None
            return words[: i - 1] + words[i + 1 :], f"{words[i - 1]} {label}", i - 1
        if glued := _GLUED.fullmatch(word):
            father = glued["father"].strip("'-")
            return words[:i] + words[i + 1 :], f"{father} {SON if glued['son'] else DAUGHTER}", i
        if _PATRONYMIC.fullmatch(_plain(word)) and len(words) > 1:
            return words[:i] + words[i + 1 :], word, i
    return words, None, None


@_remember
def _child_label(word: str) -> str | None:
    """The common spelling of "ugli" or "kizi", None for any other word."""
    plain = _plain(word)
    if _SON.fullmatch(plain):
        return SON
    return DAUGHTER if _DAUGHTER.fullmatch(plain) else None


def _assign(
    words: list[str], patronymic: str | None, place: int | None
) -> tuple[str | None, str | None, str | None]:
    """Decide which of the words is the surname and which the first name."""
    if not patronymic and len(set(map(fold_word, words))) == 1:
        words = words[:1]  # "Dilnoza Dilnoza": somebody had no way around the field for the surname
    if len(words) < 2:
        return None, words[0] if words else None, patronymic
    surname = _surname_position(words, place)
    if surname is None:
        return None, " ".join(words), patronymic
    last, rest = words[surname], words[:surname] + words[surname + 1 :]
    rest.sort(key=_looks_like_surname)  # "Karimova Ahmedova Dilnoza" has two surnames and one first name
    size = 2 if len(rest) > 1 and _is_double_name(rest[0], rest[1], patronymic) else 1
    middle = [*rest[size:], *([patronymic] if patronymic else [])]
    return last, " ".join(rest[:size]), " ".join(middle) or None


def _surname_position(words: Sequence[str], patronymic_place: int | None) -> int | None:
    """Index of the surname, or None when both words are one double first name."""
    for looks_so in (_looks_like_surname, _may_be_surname):
        places = [i for i, word in enumerate(words) if looks_so(word)]
        if places:
            return 0 if 0 in places else places[-1]
    if len(words) == 2 and _is_double_name(words[0], words[1], None):
        return None
    # The official order starts with the surname; in "Ольга Петровна Мельник" the first name comes first.
    return 1 if patronymic_place == 1 else 0


@_remember
def _looks_like_surname(word: str) -> bool:
    return _SURNAME.fullmatch(_plain(word)) is not None


@_remember
def _may_be_surname(word: str) -> bool:
    return _MAYBE_SURNAME.fullmatch(_plain(word)) is not None


def _is_double_name(first: str, second: str, patronymic: str | None) -> bool:
    """ "Muhammad Ali"; but in "Muhammad Nur Ali o'g'li" the second word belongs to the father."""
    starts = fold_word(first) in _DOUBLE_NAME_STARTS
    return starts and not (patronymic and fold_word(second) in _DOUBLE_NAME_STARTS)


@_remember
def _father_key(middle: str) -> str:
    """The father's own name from "Vali o'g'li", "Valiyevich" or "Vali"."""
    father = "".join(_plain(word) for word in middle.split() if not _child_label(word))
    match = _PATRONYMIC.fullmatch(father)
    return fold_word(match["father"] if match else father)


def _level(last: str | None, first: str | None, middle: str | None) -> NameLevel:
    """Without a surname a name counts as "first name only", even when the father's name is given."""
    if not first:
        return NameLevel.NONE
    if not last:
        return NameLevel.FIRST_ONLY
    return NameLevel.FULL if middle else NameLevel.FIRST_LAST


def same_person_key(a: ParsedName, b: ParsedName) -> bool:
    """Both names have at least first name and surname, and these are equal."""
    return a.has_surname and b.has_surname and a.key == b.key


def name_similarity(a: ParsedName, b: ParsedName) -> float:
    """Likeness of two names with surnames: 1.0 equal, about 0.9 one slip, below 0.85 different people.

    The matching engine selects its candidates by what alike names always have in common. Either one of the
    two words is equal, and the other one differs by one letter or by an ending after its first three letters.
    Or it is Russian spelling, where the consonants of both words agree (with h = g and q = k).
    """
    if not (a.has_surname and b.has_surname):
        return 0.0
    return father_similarity(
        words_similarity((a.last_key, a.first_key), (b.last_key, b.first_key)), a.middle_key, b.middle_key
    )


def words_similarity(a: NameWords, b: NameWords) -> float:
    """The part of `name_similarity` that surname and first name decide, in either order."""
    (a_last, a_first), (b_last, b_first) = a, b
    return max(
        _pair_score(_word_score(a_last, b_last), _word_score(a_first, b_first)),
        _pair_score(_word_score(a_first, b_last), _word_score(a_last, b_first)),
    )


def father_similarity(score: float, a: str, b: str) -> float:
    """The other part: what the fathers' names, where both are known, make of the likeness of the words."""
    if score < WEAK_SLIP or not (a and b):
        return score
    same_father = _is_same_father(a, b)
    if score == EXACT:
        return EXACT if same_father else OTHER_FATHER
    return min(score + SAME_FATHER_BONUS, RUSSIAN_FORM) if same_father else score - 0.1


@lru_cache(maxsize=200_000)
def _is_same_father(a: str, b: str) -> bool:
    """ "Eshboyevich" keeps only "Eshbo", so the last i (= y) of "Eshboy" does not count."""
    return a.rstrip("i") == b.rstrip("i") or _word_score(a, b) >= WEAK_SLIP


def _pair_score(last: float, first: float) -> float:
    """The weaker word decides; slips in both words at once mean two different people."""
    weaker = min(last, first)
    return weaker if max(last, first) == EXACT or weaker == RUSSIAN_FORM else last * first - 0.05


@lru_cache(maxsize=200_000)
def _word_score(a: str, b: str) -> float:
    """Likeness of two folded words."""
    if a == b:
        return EXACT
    score = _slip_score(*sorted((a, b), key=len))
    return DIFFERENT if score > DIFFERENT and _are_two_names(a, b) else score


def _slip_score(short: str, long: str) -> float:
    """Only one slip is forgiven, and only in words long enough to be sure."""
    if long == short + "a":  # Karimov / Karimova may be careless, Nodir / Nodira are two people
        return WEAK_SLIP if short.endswith(("uv", "ev")) else DIFFERENT
    if _has_pet_suffix(short, long):
        return WEAK_SLIP
    if len(short) >= 4 and _russian_form(short) == _russian_form(long):
        return RUSSIAN_FORM
    extra = len(long) - len(short)
    if extra == 0 and len(short) >= 5:
        return _replacement_score(short, long)
    if extra == 1 and len(short) >= 6 and any(long[:i] + long[i + 1 :] == short for i in range(1, len(long))):
        return ONE_SLIP
    return DIFFERENT


def _has_pet_suffix(short: str, long: str) -> bool:
    """ "Umid" and "Umidjon". The border is folded like the rest of the word: "umid" + "jun" = "umijun"."""
    return (
        len(short) >= 3
        and long.startswith(short[:3])
        and any(fold_word(short + suffix) == long for suffix in _PET_SUFFIXES)
    )


def _replacement_score(a: str, b: str) -> float:
    """Words of equal length: one wrong letter or two swapped neighbours."""
    differences = [i for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y]
    if len(differences) == 2:
        i, j = differences
        return ONE_SLIP if j == i + 1 > 1 and a[i] == b[j] and a[j] == b[i] else DIFFERENT
    if len(differences) != 1:
        return DIFFERENT
    x, y = a[differences[0]], b[differences[0]]
    if x in _VOWELS and y in _VOWELS:
        return ONE_SLIP
    return WEAK_SLIP if frozenset((x, y)) in _CLOSE_CONSONANTS else DIFFERENT


def _russian_form(word: str) -> str:
    return word.replace("lia", "la").replace("liu", "lu").translate(_RUSSIAN)


# First halves of double names: "Muhammad Ali", "Abdul Aziz".
_DOUBLE_NAME_STARTS = frozenset(
    map(fold_word, "Muhammad Muhammed Mirzo Mirza Abdul Abdu Abu Said Nur Amir Bibi".split())  # noqa: SIM905
)
# Beginnings of real names one letter apart. Brothers and sisters often get such names: never a slip.
_TWO_NAMES = [
    tuple(map(fold_word, pair.split("/")))
    for pair in """Akrom/Ikrom Aktam/O'ktam Aliyev/Allayev Amir/Umir Azam/Azim Begzod/Behzod Hasan/Husan
        Jalil/Jalol Jamil/Jamol Kamil/Kamol Karim/Karom Karima/Karina Nazar/Nazir Nosir/Nozir Omonov/Usmonov
        Sabina/Sabrina Safar/Zafar Salim/Salom Samir/Zamir Sharif/Sharof Sharip/Sharop Shokir/Shukur
        Siddiq/Sodiq Umar/Umir Zafar/Zufar Zahr/Zuhr""".split()  # noqa: SIM905
]


def _are_two_names(a: str, b: str) -> bool:
    """ "Hasan" and "Husan" with everything built from them: "Hasanov", "Husanboy"."""
    return any(
        (a.startswith(x) and b.startswith(y)) or (a.startswith(y) and b.startswith(x)) for x, y in _TWO_NAMES
    )
