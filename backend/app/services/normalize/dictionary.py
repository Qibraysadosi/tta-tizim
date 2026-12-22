"""Free-text values -> dictionary entries: courses, districts, column headings (TZ 4.4)."""

from __future__ import annotations

import re
from collections.abc import Hashable, Iterable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import TypeVar

from app.services.normalize.names import fold_word
from app.services.normalize.translit import to_latin

_SEPARATORS = re.compile(
    r"[,;/\n+&|•]|\s+(?:va|ham|hamda|yoki|bilan|ҳам|ва|ҳамда|ёки|билан|и|или)\s+", re.IGNORECASE
)
_NOT_WORD = re.compile(r"[^0-9a-z]+")
_VOWEL_RUNS = re.compile(r"[aeiu]+")
# "massajga", "Chilonzordanman", "Yunusobodlik", "bepulmi"; at least three letters must remain.
_CASE_ENDING = re.compile(r"(?<=\w{3})(?:dan|da|lik)man$|(?<=\w{3})(?:[gkq]a|ni|ning|da|dan|dagi|lik|mi)$")
# A word must be this long, and have this many consonants, to be recognised with other vowels.
MIN_TYPO_LENGTH, MIN_CONSONANTS = 6, 4

COURSE_NOISE = frozenset(
    """kurs kursi kurslar kurslari kursy kursingiz kurslaringiz dars darsi darslar darslari guruh guruhi
    bepul tekin free besplatno besplatniy pullik onlayn oflayn online offline sertifikat sertifikatli
    kasb kasbi kasblar hunar hunari soha sohasi mutaxassis mutaxassisi mutaxassislik mutaxassisligi ustasi
    yonalish yonalishi boyicha uchun haqida togrisida yangi boshlangich boshlovchilar noldan professional
    oy oylik hafta haftalik kun kunlik soat soatlik ertalabki kunduzgi kechki
    organish organmoqchi organmoqchiman organaman oqish oqimoqchi oqimoqchiman oqiyman ishlash qilish
    qatnashish qatnashmoqchi qatnashmoqchiman qatnashaman yozilish yozilmoqchi yozilmoqchiman yozilaman
    bormoqchiman boraman qiziqaman qiziqyapman istayman xohlayman hohlayman olmoqchiman edim bor bormi kerak
    mumkin iltimos salom assalom assalomu alaykum men menga manga ni ga va ham xochu na po""".split()  # noqa: SIM905
)
DISTRICT_NOISE = frozenset(
    """tuman tumani tum t shahri shahar shaxri shaxar sh sha viloyati viloyat vil v rayon rayoni rn r n
    gorod gor g oblast obl respublikasi resp dan da mahalla mahallasi mfy qishloq qishlogi kocha kochasi
    mavze mavzesi daha dahasi massiv massivi kvartal men""".split()  # noqa: SIM905
)
_Key = TypeVar("_Key", bound=Hashable)


@lru_cache(maxsize=100_000)
def normalize_text(raw: str) -> str:
    """Shared form of dictionary keys and headings: Latin, lower case, no apostrophes or punctuation."""
    return " ".join(_NOT_WORD.sub(" ", to_latin(raw).lower().replace("'", "")).split())


@dataclass(frozen=True, slots=True)
class DictEntry:
    id: int
    name: str
    aliases: tuple[str, ...] = ()
    # A generic entry ("Samarqand viloyati, tuman ko'rsatilmagan") gives way to any specific one.
    is_fallback: bool = False


@dataclass(frozen=True, slots=True)
class DictMatch:
    ids: tuple[int, ...]
    unknown: tuple[str, ...]


class DictionaryIndex:
    """Finds dictionary entries in what people typed. An uncertain value stays unknown: no guesses."""

    def __init__(
        self, entries: Iterable[DictEntry], noise: frozenset[str] = frozenset(), *, strict: bool = False
    ) -> None:
        """With `strict`, a one-word spelling counts only when nothing meaningful stands next to it:
        "kompyuter" must not swallow the different course "Kompyuter grafikasi"."""
        self._noise = noise
        self._strict = strict
        self._fallback: set[int] = set()
        self._phrases: dict[tuple[str, ...], int | None] = {}
        self._loose: dict[str, int | None] = {}
        spellings: list[tuple[tuple[str, ...], int]] = []
        for entry in entries:
            if entry.is_fallback:
                self._fallback.add(entry.id)
            spellings += [
                (tuple(normalize_text(text).split()), entry.id) for text in (entry.name, *entry.aliases)
            ]
        # Full spellings first: "bekobod" belongs to the entry spelled exactly so, not to "bekobod shahri".
        for words, entry_id in spellings:
            _remember(self._phrases, words, entry_id)
        full = set(self._phrases)
        for words, entry_id in spellings:
            if (core := self._core(words)) not in full:
                _remember(self._phrases, core, entry_id)
        self._phrases.pop((), None)
        self._longest = max(map(len, self._phrases), default=0)
        for words, found in self._phrases.items():
            if found is not None:
                for key in _loose_keys("".join(words)):
                    _remember(self._loose, key, found)

    def find(self, raw: str | None) -> int | None:
        """The single best entry for a value, or None when it is unknown or ambiguous."""
        words = normalize_text(raw or "").split()
        if (whole := self._whole(words)) is not None:
            return whole
        ids = self._scan(words)
        specific = [i for i in ids if i not in self._fallback] or ids
        return specific[0] if len(specific) == 1 else None

    def find_all(self, raw: str | None) -> DictMatch:
        """Every entry of a field that may hold several values, plus the parts nobody recognised."""
        text = raw or ""
        whole = self._whole(normalize_text(text).split())
        if whole is not None:
            return DictMatch((whole,), ())
        ids: list[int] = []
        unknown: list[str] = []
        for part in _SEPARATORS.split(text):
            words = normalize_text(part).split()
            if not self._core(words):
                continue
            whole = self._whole(words)
            found = self._scan(words) if whole is None else [whole]
            ids += [i for i in found if i not in ids]
            if not found:
                unknown.append(" ".join(part.split()))
        return DictMatch(tuple(ids), tuple(unknown))

    def _core(self, words: Sequence[str]) -> tuple[str, ...]:
        """The words that mean something: no filler words, no lonely numbers."""
        return tuple(word for word in words if not self._is_noise(word))

    def _is_noise(self, word: str) -> bool:
        return word in self._noise or word.isdecimal() or _without_ending(word) in self._noise

    def _whole(self, words: Sequence[str]) -> int | None:
        """The complete value is one spelling, perhaps with filler words around it."""
        found = self._lookup(words)
        return self._lookup(self._core(words)) if found is None else found

    def _lookup(self, words: Sequence[str]) -> int | None:
        """One spelling: as written, without the case ending of its last word, or with one slip."""
        if not words:
            return None
        spellings = tuple(words), (*words[:-1], _without_ending(words[-1]))
        for spelling in spellings:
            if spelling in self._phrases:
                return self._phrases[spelling]
        for spelling in spellings:
            for key in _loose_keys("".join(spelling)):
                if key in self._loose:
                    return self._loose[key]
        return None

    def _scan(self, words: Sequence[str]) -> list[int]:
        """Entries whose spellings stand inside a longer text; the longest spelling wins."""
        ids: list[int] = []
        single_word_ids: list[int] = []
        has_other_words = False
        position = 0
        while position < len(words):
            for size in range(min(self._longest, len(words) - position), 0, -1):
                phrase = words[position : position + size]
                is_filler = size == 1 and self._is_noise(phrase[0])
                if not is_filler and (found := self._lookup(phrase)) is not None:
                    (ids if size > 1 else single_word_ids).append(found)
                    position += size
                    break
            else:
                has_other_words = has_other_words or not self._is_noise(words[position])
                position += 1
        if self._strict and has_other_words:
            single_word_ids = []
        return list(dict.fromkeys(ids + single_word_ids))


def _remember(index: dict[_Key, int | None], key: _Key, entry_id: int) -> None:
    """Store a spelling; one that two entries share identifies neither of them."""
    index[key] = entry_id if index.get(key, entry_id) == entry_id else None


def _without_ending(word: str) -> str:
    return _CASE_ENDING.sub("", word)


@lru_cache(maxsize=100_000)
def _loose_keys(text: str) -> tuple[str, ...]:
    """Forms that forgive slips: the folded word and, if it is long, its consonants and the places of vowels.

    "yunusabad" = "yunusobod", "samarkand" = "samarqand"; but "Bahora" is not "Buxoro".
    """
    folded = fold_word(text)
    skeleton = _VOWEL_RUNS.sub("*", folded).replace("q", "k")
    is_long = len(folded) >= MIN_TYPO_LENGTH and len(skeleton.replace("*", "")) >= MIN_CONSONANTS
    return (folded, skeleton) if is_long else (folded,)
