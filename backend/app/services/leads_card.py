"""Turns the text of a lead card into fields (TZ 2.1; sample cards in appendix A).

Cards are written by several bots, forms and people, so nothing here relies on one layout. A field is found
by the words of its label ("Telefon raqami", "Рақами", "Tel") wherever it stands. Cards without labels are
read by the shape of their values, and `place_words` finishes them with the dictionaries. Label words,
layouts and the source rules are data (`CardFormats`), so a new format needs no new code.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import IntEnum
from functools import lru_cache
from typing import Any, NamedTuple

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

from app.models.enums import ParseState, SourceCode
from app.services.normalize import DictionaryIndex, PhoneValue, normalize_text, split_phones

MAX_STRAY_WORDS = 8  # more words outside the fields, and no name label: prose or an advert, not a card
MAX_REVIEW_WORDS = 60  # a longer text that was not understood is an announcement, nobody has to check it
MAX_LABEL_WORDS = 6  # in front of the label word: "Siz qaysi | kursda o'qishni xohlaysiz?"
MAX_NAME_WORDS = 4  # "Karimov Jasur Alisher o'g'li"
MIN_LAYOUT_LABELS = 3  # this many labels with the exact wording of a layout identify it
# Free text of a card is searched for courses part by part. Without limits a line of 240 words takes 20
# seconds, and everybody else has to wait: imports and the bots of the ingest API share one queue.
MAX_COURSE_WORDS = 12  # "noldan boshlab kompyuter savodxonligi va buxgalteriya kurslari"
MAX_FREE_WORDS = 100  # nobody describes a course at greater length; the rest of the text is left alone
MAX_TEXT = 4096  # characters: the limit of Telegram itself
MIN_PHONE = 5  # digits of a mistyped phone, when the card has a good one, too
AGES = range(5, 100)


def _list(phrases: str) -> tuple[str, ...]:
    return tuple(phrase.strip() for phrase in phrases.split(","))


class CardLayout(BaseModel):
    """A known way of writing cards. Recognised by a phrase, or by the exact wording of its labels."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1, max_length=40)
    source: SourceCode
    phrases: tuple[str, ...] = ()
    labels: tuple[str, ...] = ()


class CardFormats(BaseModel):
    """What the parser knows about cards; the owner can extend every list without a programmer.

    Words are given in their base form: endings ("ismi", "ismingiz", "tumandan"), letter case and the
    Cyrillic spelling of the same Uzbek word are matched automatically. When a card has several labels of
    one field ("Viloyat" and "Tuman"), the word that stands earlier in the list wins.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: tuple[str, ...] = _list("ism familiya, f.i.sh, f.i.o, ism, full name, name, имя, mijoz")
    surname: tuple[str, ...] = _list("familiya, last name")
    patronymic: tuple[str, ...] = _list("otasining ismi, sharif, отчество")
    phone: tuple[str, ...] = _list("telefon, raqam, tel, nomer, номер, mobil, phone, aloqa, bog'lanish")
    extra_contact: tuple[str, ...] = _list(
        "qo'shimcha, ikkinchi raqam, boshqa raqam, ota ona, onasi, otasi, доп, дополнительный"
    )
    age: tuple[str, ...] = _list("yosh, возраст, age")
    district: tuple[str, ...] = _list(
        "tuman, район, hudud, manzil, yashash, yashaysiz, адрес, shahar, shahr, город, city, viloyat, область"
    )
    course: tuple[str, ...] = _list(
        "kurs, tanlagan kurs, yo'nalish, направление, course, mutaxassislik, специальность, kasb"
    )
    # Titles and greetings: never part of a person's data.
    headings: tuple[str, ...] = _list(
        "yangi lid, yangi ariza, yangi mijoz, yangi murojaat, lid, ariza, keldi, tushdi, новая заявка, "
        "новый лид, new lead, instagram, facebook, telegram, sayt, assalomu alaykum, salom, hurmatli, diqqat"
    )
    # The table of sources, checked from top to bottom. These are assumptions about who writes how (TZ 2.1):
    # the real Instagram card was not available, see docs/IMPORT-TELEGRAM.md.
    layouts: tuple[CardLayout, ...] = (
        CardLayout(name="instagram", source=SourceCode.INSTAGRAM_BOT, phrases=("insta",)),
        CardLayout(
            name="yangi_ariza",
            source=SourceCode.SITE,
            phrases=("yangi ariza", "новая заявка"),
            labels=("ismi", "yoshi", "raqami", "tuman", "tanlagan kursi", "qo'shimcha aloqa"),
        ),
        CardLayout(
            name="meta_forma",
            source=SourceCode.META_FORM,
            labels=("ism", "telefon raqami", "yoshi", "tumani", "kurs"),
        ),
    )

    @field_validator(
        "name",
        "surname",
        "patronymic",
        "phone",
        "extra_contact",
        "age",
        "district",
        "course",
        "headings",
    )
    @classmethod
    def _has_a_word(cls, words: tuple[str, ...]) -> tuple[str, ...]:
        # A saved change reads all cards again: without a single word this part would vanish from every lead.
        if not any(map(normalize_text, words)):
            raise PydanticCustomError("no_words", "at least one word is required")
        return words


DEFAULT_FORMATS = CardFormats()


@dataclass(frozen=True, slots=True)
class ParsedCard:
    """Fields of one card, as written; the first phone is the primary one."""

    raw_name: str = ""
    phones: list[PhoneValue] = field(default_factory=list)
    age: int | None = None
    raw_district: str | None = None
    raw_course: str | None = None
    state: ParseState = ParseState.UNRECOGNIZED
    format: str | None = None
    # How many fields were found by their labels; 0 for short cards such as "Malika, 00 111 22 33, massaj".
    labelled: int = 0
    # True when no label named the field. Then the name is the first phrase that looks like one, and the
    # course a phrase that says so ("massaj kursi"); the dictionaries may correct both.
    name_guessed: bool = False
    course_guessed: bool = False
    # Phrases that no label explains, in their order; the guessed name is not among them, guessed courses are.
    words: tuple[str, ...] = ()
    # Fields whose label is not in the settings, as (label, value): "Qiziqishi: massaj".
    unknown: tuple[tuple[str, str], ...] = ()
    people: int = 1  # in one post; only the first one becomes a lead


class _Kind(IntEnum):
    """Meaning of a label. If a label mentions several things, the smallest one decides:
    "Qo'shimcha telefon raqami" is an extra contact, "Ism va telefon" is a name."""

    EXTRA = 0
    NAME = 1
    SURNAME = 2
    PATRONYMIC = 3
    PHONE = 4
    AGE = 5
    DISTRICT = 6
    COURSE = 7
    HEADING = 8


_NAMES = (_Kind.SURNAME, _Kind.NAME, _Kind.PATRONYMIC)  # in the order of a full name
_CONTACTS = (_Kind.PHONE, _Kind.EXTRA)


class _Keyword(NamedTuple):
    kind: _Kind
    rank: int  # place in the list of its field
    words: tuple[str, ...]


class _Word(NamedTuple):
    start: int
    end: int
    key: str


class _Label(NamedTuple):
    """A label inside a line: `line[start:end]` is its wording, its value begins at `value`."""

    kind: _Kind
    rank: int
    start: int
    end: int
    value: int
    is_weak: bool  # nothing separates it from the value: "Kurs massaj", but also "Kurs boshlandi"


# ---------------------------------------------------------------------------------------------- characters
_KEYCAP = re.compile("\\d\ufe0f?\u20e3")
_INVISIBLE = re.compile("[\u00ad\u200b-\u200f\u2060-\u2064\ufe00-\ufe0f]")
_MARKUP = re.compile(r"\*+|`+|~~|__|</?(?:b|i|u|s|a|p|br|em|strong|code|pre|span)\b[^<>\n]*>", re.IGNORECASE)
_ACUTE = str.maketrans("´", "'")  # typed for the letter o'; NFKC would make a space of it: "O ktam"
_DASHES = str.maketrans(dict.fromkeys("‐‑‒–—―−", "-"))
_SYMBOL = re.compile(r"""[^\w\s.,;:'"ʻʼ‘’`´«»()\[\]<>+\-/\\|&№#@%=?!•·]""")
_NUMBERING = re.compile(r"^\d{1,2}[.)]\s+(?=\D)")
_WORD = re.compile(r"(?:[^\W\d_]{1,2}\.){2,}[^\W\d_]{0,2}|[^\W_]+(?:['ʻʼ‘’`´][^\W_]+)*")

# --------------------------------------------------------------------------------- what follows a label
_COLON = re.compile(r"[\s)]*[:=?][\s:=?]*")
_DASH = re.compile(r"\s*-+\s*")
_BEFORE_PHONE = re.compile(r"\s+(?=\+?\(?\d[\d ().\-]{6,}\d)")
_PHRASE_TAIL = re.compile(r"[^:=?,;|\d]{1,60}?[:=?][\s:=?]*")  # "Qaysi kursga | yozilmoqchisiz? …"
_NOTHING_MORE = re.compile(r"[\s.]*$")
_BEFORE_WORD = re.compile(r"\s+(?=[^\W\d])")
_BEFORE_NUMBER = re.compile(r"\s+(?=\d)")
_COMMA = re.compile(r"[,;|!]|\.\s")
# Uzbek possessive and case endings, then Russian ones: "ism" also means "ismi" and "ismingizni", but not
# "ismoilov"; "tel" does not mean "telegram".
_ENDING = re.compile(
    r"(?:s?i|i?m|i?ng|i?ngiz|i?miz|lar|lari|laringiz)?(?:ni|ga|da|dan|ning|dagi)?|a|y|e|u|om|noy|naya"
)

# ------------------------------------------------------------------------------------------------- values
_DATE_OR_TIME = re.compile(
    r"\b\d{1,2}[./-]\d{1,2}[./-](?:19|20)\d{2}\b|\b20\d{2}-\d{2}-\d{2}\b|\b\d{1,2}:\d{2}(?::\d{2})?\b"
)
_AGE_WORD = r"\s*(?:yosh\w*|ёш\w*|лет|года?|let)\b"
_AGE_INSIDE = re.compile(rf"(?<!\d)(\d{{1,2}}){_AGE_WORD}(?:\s*da\b)?", re.IGNORECASE)
_PHONE_RUN = re.compile(  # seven or more digits that stand together, up to the last of them
    r"\+?\(?(?>"
    rf"(?:998[ ().\-]*)?\d(?:[ ().\-]*\d){{8}}(?=[ .\-]+\d\d?{_AGE_WORD})"  # "00 111 22 33 | 20 yosh"
    r"|\d(?:[ ().\-]*\d){6,}"
    r")(?!\s*(?:so['ʻ‘’`]?m|sum|сум|сўм|ming|\$|usd))",  # "15 000 000 so'm" is a price
    re.IGNORECASE,
)
_NUMBER = re.compile(r"\d+")
# "00 111-22-33/44" are two phones, and 44 is nobody's age; but in "001112233/24/massaj" it is one.
_OTHER_ENDING = re.compile(rf"\n/\d\d\b(?!\s*/|{_AGE_WORD})", re.IGNORECASE)
_PARENTHESES = re.compile(r"\([^)]*\)?")
_PIECES = re.compile(r"[,;|•·/\n\t!?]+|\.\s|\s-+\s|\s{3,}")
_NAME_WORD = re.compile(r"[^\W\d_]+(?:['ʻʼ‘’`´.\-][^\W\d_]*)*")
_FULL_NAME = re.compile(r".+ \w+ ?(?:[ou]gl[iy]|[qk][iy]z[iy])")  # "karimova dilnoza alisher qizi"
# First names that are also districts: "Furqat" and "Karimov Ulug'bek" are people.
_NAMES_OF_BOTH = frozenset(
    _list(
        "ulugbek, furqat, furkat, hamza, xamza, muborak, marhamat, marxamat, shirin, nishon, navbahor, "
        "navbaxor"
    )
)
_BLANK = re.compile(r"(?<!mirzo)(?<!мирзо)\s+", re.IGNORECASE)  # "Mirzo Ulug'bek" is one word: the district
_FOREIGN = re.compile(r"@\w|:|\bwww\.|\bt\.me/", re.IGNORECASE)  # a nickname, a link, some other field
_OTHER_FIELD = re.compile(r"^([^\W\d_][^:\n]{0,40}):\s*(\S.*)$", re.MULTILINE)
_EDGES = ' \t.,;:|/\\-•·!?#"«»<>[]_'
_ID_LABELS = frozenset({"id", "aydi"})  # "Telegram ID: 712345678" has the nine digits of a phone
# Unknown fields that cannot be the course or the district of the person, whatever stands behind them:
# "Manba: SMM" names who brought the lead, and nobody lives in "Filial: Chilonzor" or "Ish joyi: Chilonzor".
_OTHER_MATTERS = _ID_LABELS | frozenset(
    _list(
        "manba, source, istochnik, platforma, kanal, operator, menejer, masul, filial, markaz, ish, "
        "tugilgan, sana, vaqt, data, date, time"
    )
)
_NOTHING = frozenset({"yoq", "nomalum", "net", "none", "null", "kiritilmagan", "korsatilmagan"})


@lru_cache(maxsize=20_000)
def _key(word: str) -> str:
    """Comparable form of one word: Latin, lower case, letters and digits only."""
    return re.sub(r"\W", "", normalize_text(word))


@lru_cache(maxsize=5_000)  # labels repeat from card to card, and every line is examined several times
def _words(text: str) -> tuple[_Word, ...]:
    found = (_Word(match.start(), match.end(), _key(match.group())) for match in _WORD.finditer(text))
    return tuple(word for word in found if word.key)


def _keys(text: str) -> tuple[str, ...]:
    return tuple(word.key for word in _words(text))


def _clean_lines(text: str) -> list[str]:
    """Lines without markup, emoji, bullets and numbering; decorative letters (𝐈𝐬𝐦) become plain ones."""
    text = unicodedata.normalize("NFKC", text[:MAX_TEXT].translate(_ACUTE)).translate(_DASHES)
    text = _INVISIBLE.sub("", _MARKUP.sub("", _KEYCAP.sub(" ", text)))
    lines = (_SYMBOL.sub(" ", line).lstrip(" \t-•·>").rstrip() for line in text.splitlines())
    return [_NUMBERING.sub("", line) for line in lines if line]


class _Vocabulary:
    """`CardFormats` prepared for searching."""

    def __init__(self, formats: CardFormats) -> None:
        lists = {
            _Kind.EXTRA: formats.extra_contact,
            _Kind.NAME: formats.name,
            _Kind.SURNAME: formats.surname,
            _Kind.PATRONYMIC: formats.patronymic,
            _Kind.PHONE: formats.phone,
            _Kind.AGE: formats.age,
            _Kind.DISTRICT: formats.district,
            _Kind.COURSE: formats.course,
            _Kind.HEADING: formats.headings,
        }
        keywords = [
            _Keyword(kind, rank, words)
            for kind, phrases in lists.items()
            for rank, words in enumerate(map(_keys, phrases))
            if words
        ]
        self._keywords: defaultdict[str, list[_Keyword]] = defaultdict(list)  # by their first letter
        for keyword in sorted(keywords, key=lambda keyword: -len("".join(keyword.words))):
            self._keywords[keyword.words[0][0]].append(keyword)
        self._layouts = [
            (
                layout,
                [" ".join(keys) for phrase in layout.phrases if (keys := _keys(phrase))],
                {_keys(label) for label in layout.labels},
            )
            for layout in formats.layouts
        ]
        self.cover = lru_cache(maxsize=10_000)(self._find_keywords)

    def _find_keywords(self, keys: tuple[str, ...]) -> tuple[_Keyword | None, ...]:
        """For every word the keyword that covers it; longer keywords are tried first."""
        covered: list[_Keyword | None] = []
        while len(covered) < len(keys):
            rest = keys[len(covered) :]
            found = next((k for k in self._keywords.get(rest[0][0], ()) if _begins_with(rest, k.words)), None)
            covered += [found] * (len(found.words) if found else 1)
        return tuple(covered)

    def _runs(self, line: str) -> list[tuple[_Keyword, int, int]]:
        """Neighbouring label words are one label: "Telefon raqami", "Familiya, ism"."""
        runs: list[tuple[_Keyword, int, int]] = []
        words = _words(line)
        for word, keyword in zip(words, self.cover(tuple(word.key for word in words)), strict=True):
            if keyword is None or keyword.kind == _Kind.HEADING:
                continue
            if runs:
                last, start, end = runs[-1]
                both_names = last.kind in _NAMES and keyword.kind in _NAMES
                if re.fullmatch(r"[\s/()\-,]*" if both_names else r"[\s/()\-]*", line[end : word.start]):
                    runs[-1] = (min(last, keyword), start, word.end)
                    continue
            runs.append((keyword, word.start, word.end))
        return runs

    def labels(self, line: str) -> list[_Label]:
        """Label words whose surroundings show that a value follows them."""
        found: list[_Label] = []
        runs = self._runs(line)
        limits = [*(start for _, start, _ in runs[1:]), len(line)]
        for (keyword, start, end), limit in zip(runs, limits, strict=False):
            before = line[found[-1].value if found else 0 : start]
            piece = _COMMA.split(before)[-1]
            # The label opens the line or the part after a comma, but not the value of another label.
            opens = not piece.strip() and (not found or bool(before.strip()))
            is_contact = keyword.kind in _CONTACTS
            after = line[end:]
            tail = _PHRASE_TAIL.match(after)
            match = (
                _COLON.match(after)
                or (_DASH.match(after) if opens else None)
                or (_BEFORE_PHONE.match(after) if is_contact else None)
                or (tail if tail and end + tail.end() <= limit else None)
                or (_NOTHING_MORE.match(after) if not before.strip() else None)
            )
            is_weak = match is None
            if is_weak and opens and not is_contact:
                match = (_BEFORE_NUMBER if keyword.kind == _Kind.AGE else _BEFORE_WORD).match(after)
            if match is None or len(piece.split()) > MAX_LABEL_WORDS:
                continue
            # "Siz qaysi kursni tanlaysiz?" is one phrase, but "Malika tel: …" is a value and a label.
            if not is_contact and (not found or piece != before) and not _NUMBER.search(piece):
                start -= len(piece.lstrip())
            found.append(_Label(keyword.kind, keyword.rank, start, end, end + match.end(), is_weak))
        return found

    def kind_of(self, phrase: str) -> _Kind | None:
        """Kind of a phrase that ends with its label: "Chilonzor tumani", "massaj kursi"."""
        covered = self.cover(_keys(phrase))
        return covered[-1].kind if covered and covered[-1] and not covered[0] else None

    def without_labels(self, phrase: str) -> str:
        """Drop headings from both ends of a phrase; nothing is left of a phrase of label words only."""
        words = _words(phrase)
        covered = self.cover(tuple(word.key for word in words))
        if all(covered):
            return ""
        own = [word for word, keyword in zip(words, covered, strict=True) if not _is_heading(keyword)]
        return phrase[own[0].start : own[-1].end]

    def layout(
        self, text: str, labels: Iterable[tuple[str, ...]] = (), author: str = ""
    ) -> CardLayout | None:
        """The first layout of the table that fits a phrase of the text (or of its author's name) or the
        wording of the labels."""
        keys = f" {' '.join((*_keys(author), *_keys(text)))}"
        wording = set(labels)
        for layout, phrases, exact in self._layouts:
            if any(f" {phrase}" in keys for phrase in phrases) or len(wording & exact) >= MIN_LAYOUT_LABELS:
                return layout
        return None


def _is_heading(keyword: _Keyword | None) -> bool:
    return keyword is not None and keyword.kind == _Kind.HEADING


def _begins_with(keys: Sequence[str], words: tuple[str, ...]) -> bool:
    return len(keys) >= len(words) and all(
        key.startswith(word) and _ENDING.fullmatch(key, len(word))
        for key, word in zip(keys, words, strict=False)
    )


@lru_cache(maxsize=16)
def _vocabulary(formats: CardFormats) -> _Vocabulary:
    return _Vocabulary(formats)


# ------------------------------------------------------------------------------------------------ reading
@dataclass(slots=True)
class _Item:
    label: _Label
    wording: str
    value: str


@dataclass(frozen=True, slots=True)
class _Reading:
    items: list[_Item]
    stray: list[str]  # lines and parts of lines that belong to no label
    foreign: list[tuple[str, str]]  # labels that the vocabulary does not have, with their values

    def values(self, kind: _Kind) -> list[str]:
        """Values of one field: the preferred label first; phones stay in the order of the card."""
        items = [item for item in self.items if item.label.kind == kind and item.value]
        if kind not in _CONTACTS:
            items.sort(key=lambda item: (item.label.is_weak, item.label.rank))
        return [item.value for item in items]

    def wording(self) -> list[tuple[str, ...]]:
        return [_keys(item.wording) for item in self.items]


@lru_cache(maxsize=1)  # `parse_card` and `guess_source` ask about the same text one after the other
def _read(text: str, vocabulary: _Vocabulary) -> _Reading:
    items: list[_Item] = []
    stray: list[str] = []
    foreign: list[tuple[str, str]] = []
    waiting: _Item | None = None  # a label whose value stands on the next line
    for line in _clean_lines(text):
        labels = vocabulary.labels(line)
        if labels:
            stray.append(line[: labels[0].start])
            ends = [label.start for label in labels[1:]] + [len(line)]
            for label, end in zip(labels, ends, strict=True):
                items.append(
                    _Item(label, line[label.start : label.end], line[label.value : end].strip(" ,;|"))
                )
            waiting = None if items[-1].value else items[-1]
        elif waiting:
            waiting.value = line
            waiting = None
        elif (other := _OTHER_FIELD.match(line)) and other[2].startswith("//"):
            continue  # "https://…" is no field
        elif other:
            # Of a field that nobody asked for ("Sana: 22.12.2026") nothing is needed, except when it holds a
            # phone. "Yangi lid: Malika, …" is no field at all, only a title in front of the card.
            keys = _keys(other[1])
            is_title = all(map(_is_heading, vocabulary.cover(keys)))
            if not is_title:
                foreign.append((other[1].strip(), other[2]))
            has_phone = any(phone.e164 for phone in _cut_phones(other[2])[1])
            if is_title or (has_phone and _ID_LABELS.isdisjoint(keys)):
                stray.append(other[2])
        else:
            stray.append(line)
    if len(items) == 1 and items[0].label.is_weak and items[0].label.kind != _Kind.AGE:
        # A single label without a separator may be the start of a sentence: "Kurs boshlandi".
        item = items.pop()
        stray.append(f"{item.wording} {item.value}")
    return _Reading(items, stray, foreign)


# ------------------------------------------------------------------------------------------------- values
def _tidy(value: str) -> str:
    """A value without decoration; "-" and "yo'q" mean that nothing was given."""
    text = " ".join(value.split()).strip(_EDGES)
    return "" if _key(text) in _NOTHING else text


def _digits(text: str) -> int:
    return sum(map(str.isdigit, text))


def _phones_in(value: str) -> list[PhoneValue]:
    """Phones of a phone field. An incomplete number is kept too: it is marked as invalid, not lost."""
    return [phone for phone in split_phones(value) if _digits(phone.raw) >= 3]


def _is_attempt(raw: str) -> bool:
    """Is a wrong number in free text meant as a phone? It has about the length of one. Fourteen digits may
    also be a personal number (JShShIR), which must not be taken, so a longer one needs the country code."""
    digits = re.sub(r"\D", "", raw)
    return 7 <= len(digits) <= (15 if digits.startswith("998") else 13)


def _parts_of(run: str) -> list[str]:
    """Separate an age from the phone beside it, "20 001112233" or "20 - 00 111 22 33", but only when a part
    is a complete number: in "00 111 22 33 44" nobody knows what is wrong."""
    for parts in ([run], re.split(r"\s-+\s", run), run.split()):
        if any(phone.e164 for part in parts for phone in split_phones(part)):
            return parts
    return [run]


def _cut_phones(text: str) -> tuple[str, list[PhoneValue]]:
    """Take the phones out of free text, mistyped ones too."""
    phones: list[PhoneValue] = []

    def take(match: re.Match[str]) -> str:
        rest: list[str] = []
        for part in _parts_of(match[0]):
            found = [phone for phone in split_phones(part) if phone.e164 or _is_attempt(phone.raw)]
            phones.extend(found)
            if not found:
                rest.append(part)
        return match[0] if rest == [match[0]] else "\n".join(("", *rest, ""))

    return _PHONE_RUN.sub(take, _DATE_OR_TIME.sub(" ", text)), phones


def _age(value: str) -> int | None:
    """The only number of the value; "18-25" is an answer from a list, not an age."""
    numbers = _NUMBER.findall(value)
    is_single = len(numbers) == 1 and len(numbers[0]) <= 2
    return int(numbers[0]) if is_single and int(numbers[0]) in AGES else None


def _is_name(phrase: str) -> bool:
    words = phrase.split()
    return 0 < len(words) <= MAX_NAME_WORDS and all(map(_NAME_WORD.fullmatch, words))


def _is_full_name(phrase: str) -> bool:
    """A name that ends with the father's name, as in a passport: nobody chats like that."""
    return _is_name(phrase) and _FULL_NAME.fullmatch(normalize_text(phrase)) is not None


@dataclass(slots=True)
class _Loose:
    """What a text without labels tells by the shape of its parts."""

    phones: list[PhoneValue]
    ages: list[str]
    district: str | None = None
    words: list[str] = field(default_factory=list)
    courses: list[str] = field(default_factory=list)  # those of the words that say so: "massaj kursi"

    def unexplained(self) -> list[str]:
        return [phrase for phrase in self.words if phrase not in self.courses]


def _explain(text: str, vocabulary: _Vocabulary) -> _Loose:
    text, phones = _cut_phones(text)
    text = _PARENTHESES.sub(" ", _OTHER_ENDING.sub("\n", text) if phones else text)
    loose = _Loose(phones, _AGE_INSIDE.findall(text))
    for piece in _PIECES.split(_AGE_INSIDE.sub("\n", text)):
        phrase = _tidy(piece)
        if phrase.isdecimal():
            loose.ages.append(phrase)
            continue
        phrase = "" if _FOREIGN.search(phrase) else vocabulary.without_labels(phrase)
        if not any(map(str.isalpha, phrase)):
            continue
        kind = vocabulary.kind_of(phrase)
        if kind == _Kind.DISTRICT and not loose.district:
            loose.district = phrase
            continue
        loose.words.append(phrase)
        if kind == _Kind.COURSE:
            loose.courses.append(phrase)
    return loose


def _first_text(values: Iterable[str]) -> tuple[str | None, list[PhoneValue]]:
    """The first usable value and the phones that were written next to it."""
    for value in values:
        text, phones = _cut_phones(value)
        if tidy := _tidy(text if phones else value):
            return tidy, phones
    return None, []


def _unique(phones: Iterable[PhoneValue]) -> list[PhoneValue]:
    """Every number once. Beside a good one, a part of it ("111 22 33" of "OO 111 22 33") and a number of a
    few digits ("Ariza raqami: 1254") are no phones."""
    unique: dict[str, PhoneValue] = {}
    for phone in phones:
        unique.setdefault(phone.e164 or phone.raw, phone)
    good = [phone.e164 for phone in unique.values() if phone.e164]

    def is_needless(phone: PhoneValue) -> bool:
        digits = re.sub(r"\D", "", phone.raw)
        return len(digits) < MIN_PHONE or any(number.endswith(digits) for number in good)

    return [phone for phone in unique.values() if phone.e164 or not good or not is_needless(phone)]


# ------------------------------------------------------------------------------------------------- result
def parse_card(text: str, formats: CardFormats = DEFAULT_FORMATS) -> ParsedCard:
    """Read one card. Never fails: a text without usable data gives the state `unrecognized`."""
    vocabulary = _vocabulary(formats)
    reading = _read(text, vocabulary)

    names: list[str] = []
    beside_name: list[_Loose] = []
    for kind in _NAMES:
        parts = (_explain(value, vocabulary) for value in reading.values(kind))
        if part := next((part for part in parts if part.unexplained()), None):
            names.append(part.unexplained()[0])
            part.words.remove(names[-1])
            beside_name.append(part)
    district, district_phones = _first_text(reading.values(_Kind.DISTRICT))
    course, course_phones = _first_text(reading.values(_Kind.COURSE))
    age = next(filter(None, map(_age, reading.values(_Kind.AGE))), None)
    main = [phone for value in reading.values(_Kind.PHONE) for phone in _phones_in(value)]
    extra = [phone for value in reading.values(_Kind.EXTRA) for phone in _phones_in(value)]
    labelled = sum(map(bool, (names, main or extra, age, district, course)))

    beside_phone = (_explain(value, vocabulary) for value in reading.values(_Kind.PHONE))
    loose = [*beside_name, _explain("\n".join(reading.stray), vocabulary), *beside_phone]
    words = [phrase for part in loose for phrase in part.words]
    phones = [
        *main,
        *(p for part in beside_name for p in part.phones),
        *extra,
        *district_phones,
        *course_phones,
    ]
    phones += [phone for part in loose for phone in part.phones]
    unexplained = [phrase for part in loose for phrase in part.unexplained()]
    full_name = next(filter(_is_full_name, unexplained), None)
    stray_words = sum(len(phrase.split()) for phrase in unexplained if phrase != full_name)
    is_prose = not names and stray_words > MAX_STRAY_WORDS
    if is_prose or not (labelled or phones):  # words alone are no evidence of a card
        return ParsedCard()

    is_unknown_layout = len(reading.foreign) > max(len(reading.items), 1)
    name_guessed = not names and not is_unknown_layout
    guess = (full_name or next(filter(_is_name, unexplained), "")) if name_guessed else ""
    if guess:
        words.remove(guess)
    layout = vocabulary.layout(text, reading.wording())
    card = ParsedCard(
        raw_name=guess or " ".join(names),
        phones=_unique(phones),
        age=age or next(filter(None, (_age(number) for part in loose for number in part.ages)), None),
        raw_district=district or next(filter(None, (part.district for part in loose)), None),
        raw_course=course or ", ".join(phrase for part in loose for phrase in part.courses) or None,
        format=layout.name if layout else ("labelled" if labelled else "short"),
        labelled=labelled,
        name_guessed=name_guessed,
        course_guessed=course is None,
        words=tuple(words),
        unknown=tuple(field for field in reading.foreign if _OTHER_MATTERS.isdisjoint(_keys(field[0]))),
        people=_people(reading, labelled),
    )
    return replace(card, state=_state(card))


def _people(reading: _Reading, labelled: int) -> int:
    """How many people a post names: behind the same label again and again ("Operator ismi" is another one),
    or line by line, each with a phone."""
    if labelled:
        names = {
            (_keys(item.wording), _keys(item.value))
            for item in reading.items
            if item.label.kind == _Kind.NAME and item.value
        }
        return max(Counter(wording for wording, _ in names).values(), default=1)
    lines = [_cut_phones(line) for part in reading.stray for line in part.splitlines()]
    return max(sum(any(phone.e164 for phone in phones) and bool(_words(rest)) for rest, phones in lines), 1)


def _state(card: ParsedCard) -> ParseState:
    """`ok`: a name or a phone and at least one more field; `partial`: anything else that is useful."""
    person = bool(card.raw_name) + bool(card.phones)
    details = any((card.age, card.raw_district, card.raw_course))
    if person == 2 or (person and details):
        return ParseState.OK
    return ParseState.PARTIAL if person or details else ParseState.UNRECOGNIZED


def place_words(card: ParsedCard, courses: DictionaryIndex, districts: DictionaryIndex) -> ParsedCard:
    """Explain the phrases without labels with the dictionaries: "massaj" is a course, "Chilonzor" a district.

    A guessed name is examined last: it may hold a course or a district too, or be nothing but these. Fields
    with a label that nobody has taught yet ("Qiziqishi: massaj") only fill what is still missing.
    """
    name, district = card.raw_name, card.raw_district
    # "kompyuter grafikasi kursi" says itself that it is a course: it stays whole when nobody knows it. Of
    # "Malika massaj kursi" only the known end is the course.
    stated = (card.raw_course or "").split(", ")
    found: list[str] = []
    left: list[str] = []
    crowded = ""  # the first phrase with a district; the name may stand in it, too
    examined = 0
    for phrase in card.words:
        if examined >= MAX_FREE_WORDS:
            left.append(phrase)
            continue
        examined += len(phrase.split())
        if card.course_guessed:
            course, rest = _cut_course(phrase, courses)
            if phrase in stated and not (course and phrase.endswith(course)):
                course, rest = phrase, ""
            phrase = rest
            if course:
                found.append(course)
        joined = f"{district}, {phrase}" if district else phrase  # "Toshkent shahri, Chilonzor"
        if None not in (districts.find(phrase), districts.find(joined)):
            crowded = crowded or phrase
            district = joined
        elif phrase:
            left.append(phrase)
    if card.name_guessed:
        if card.course_guessed:
            course, name = _cut_course(name, courses)
            found = [course, *found] if course else found
        if not district and not _is_full_name(name):
            district, name = _cut_district(name, districts)
        if not name and (name := next(filter(_is_name, left), "")):
            left.remove(name)
        if not name and district:  # "massaj 00 111 22 33 Dilnoza Qibray"
            part, rest = _cut_district(crowded, districts)
            if part and _is_name(rest):
                district, name = district.replace(crowded, part, 1), rest
    raw_course = ", ".join(found) or card.raw_course
    for _, value in card.unknown:
        if not raw_course and (match := courses.find_all(value)).ids and not match.unknown:
            raw_course = value
        elif not district and districts.find(value) is not None:
            district = value
    card = replace(card, raw_name=name, raw_course=raw_course, raw_district=district, words=tuple(left))
    return replace(card, state=_state(card))


def with_stated(card: ParsedCard, stated: Mapping[str, Any]) -> ParsedCard:
    """The card with fields that its sender has told apart from the text. They win, and nothing is guessed
    any more: call it after `place_words`."""
    card = replace(card, **stated, words=(), name_guessed=False, course_guessed=False)
    return replace(card, state=_state(card))


def _cut_course(phrase: str, courses: DictionaryIndex) -> tuple[str | None, str]:
    """The longest part of a phrase that names courses, and the rest of the phrase."""
    words = phrase.split()
    searched = words[:MAX_FREE_WORDS]
    for size in range(min(len(searched), MAX_COURSE_WORDS), 0, -1):
        for start in range(len(searched) - size + 1):
            if courses.find_all(" ".join(words[start : start + size])).ids:
                first, last = _without_strangers(words, start, start + size, courses)
                return " ".join(words[first:last]), " ".join(words[:first] + words[last:])
    return None, phrase


def _without_strangers(words: list[str], first: int, last: int, courses: DictionaryIndex) -> tuple[int, int]:
    """Narrow `words[first:last]` down to the course: a spelling of two words is also found among others, and
    in "Malika kompyuter savodxonligi" the first word is the name of the person."""
    ids = courses.find_all(" ".join(words[first:last])).ids

    def is_stranger(word: str, pair: list[str], rest: list[str]) -> bool:
        return (
            bool(courses.find_all(word).unknown)  # neither a course nor a filler such as "kursi"
            and not courses.find_all(" ".join(pair)).ids
            and courses.find_all(" ".join(rest)).ids == ids
        )

    while last - first > 1 and is_stranger(words[first], words[first : first + 2], words[first + 1 : last]):
        first += 1
    while last - first > 1 and is_stranger(words[last - 1], words[last - 2 : last], words[first : last - 1]):
        last -= 1
    return first, last


def _cut_district(phrase: str, districts: DictionaryIndex) -> tuple[str | None, str]:
    """The district at the end of "Malika Chilonzor", or at the beginning of "Chilonzor Malika". The shortest
    ending that is known is taken, because a district is also found inside a longer text."""
    words = _BLANK.split(phrase)
    if not _NAMES_OF_BOTH.isdisjoint(map(_key, words)):
        return None, phrase
    for start in range(len(words) - 1, -1, -1):
        found = districts.find(" ".join(words[start:]))
        if found is None:
            continue
        end = len(words)
        # Nothing stands in front of it, so what follows and means nothing for a district is the name.
        while not start and end > 1 and districts.find(" ".join(words[: end - 1])) == found:
            if not districts.find_all(words[end - 1]).unknown:
                break
            end -= 1
        return " ".join(words[start:end]), " ".join((*words[:start], *words[end:]))
    return None, phrase


def may_be_card(text: str, formats: CardFormats = DEFAULT_FORMATS) -> bool:
    """Should a person look at this text although no field was recognised (TZ 2.1, the "tanilmadi" list)?

    Yes for a short text with something like a phone number, with lines like "label: value" or with the
    title of a known layout. Greetings, long adverts and announcements are not worth anybody's time.
    """
    lines = "\n".join(_clean_lines(text))
    if len(lines.split()) > MAX_REVIEW_WORDS:
        return False
    return (
        _PHONE_RUN.search(_DATE_OR_TIME.sub(" ", lines)) is not None
        or len(_OTHER_FIELD.findall(lines)) >= 2
        or _vocabulary(formats).layout(text) is not None
    )


def guess_source(text: str, author: str | None = None, formats: CardFormats = DEFAULT_FORMATS) -> SourceCode:
    """Where a card came from, judged by its wording and the name that signs the post.

    The channel mixes leads of several bots and the export does not name them, so this is an assumption;
    its rules stand in one table, `CardFormats.layouts`.
    """
    vocabulary = _vocabulary(formats)
    layout = vocabulary.layout(text, _read(text, vocabulary).wording(), author or "")
    return layout.source if layout else SourceCode.OTHER
