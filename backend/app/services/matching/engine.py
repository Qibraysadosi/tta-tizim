"""Is this person in the voucher system? The owner's rules Q1-Q3 (TZ 4.6). Pure functions, no database.

* Q1  - the full name is the same. A common phone alone never counts.
* Q2a - only a first name is known: a citizen added since D1 has this first name and one of the phones.
        "Dilnozaxon" with the phone of Dilnoza is found as well, but marked: likeness counts in every rule
        that compares two people directly.
* Q2b - only a first name is known: exactly one citizen added since D1 has it.
* Q3  - a citizen with this first name got a voucher since D2 for one of the chosen courses.

An answer that rests on a first name alone (Q2b, and Q3 without a common phone) always asks to check.

The first rule that fits is recorded. These are the owner's decisions: they are followed literally and not
made cleverer. Dates (D1 is `added_since`, D2 is `voucher_since`), thresholds and switches come from the
`matching` settings.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Any

from app.models.enums import MatchFlag, MatchRule, NameLevel
from app.services.app_settings import MatchingSettings
from app.services.normalize import (
    SAME_FATHER_BONUS,
    NameWords,
    ParsedName,
    father_similarity,
    words_similarity,
)

# Raise it when a change here or in name cleaning can change answers: stored matches carry it.
ENGINE_VERSION = "2"


class NotFoundReason(StrEnum):
    """Which condition was closest to being met when nobody was found."""

    NO_NAME = "no_name"
    SEVERAL_PEOPLE = "several_people"  # Q2b: more than one recent citizen has this first name
    NOT_RECENT = "not_recent"  # Q2: citizens with this first name exist, but none was added since D1
    ONLY_PHONE = "only_phone"  # Q1: the phone is in the system under another name
    NOT_LISTED = "not_listed"


@dataclass(frozen=True, slots=True)
class Subject:
    """Somebody we look for: a lead or a row of the "enrolled" sheet."""

    id: int
    name: ParsedName
    phones: frozenset[str]
    course_ids: frozenset[int]


@dataclass(frozen=True, slots=True)
class Candidate:
    """A row of the voucher system."""

    id: int
    name: ParsedName
    phones: frozenset[str]
    course_id: int | None
    added_on: date | None
    voucher_on: date | None
    is_ours: bool


@dataclass(frozen=True, slots=True)
class MatchResult:
    """The decision about one subject.

    `confidence` is the likeness of the full names, so only Q1 has it. `detail` explains the decision with
    codes and numbers, never with personal data:

    others      how many other people fit equally well
    phone       whether the chosen citizen has a phone of the subject
    similarity  likeness of the closest full name
    date        the setting with the date limit that was applied
    reason      why nobody was found (NotFoundReason)
    """

    is_found: bool
    rule: MatchRule | None = None
    citizen_id: int | None = None
    confidence: float | None = None
    flags: tuple[MatchFlag, ...] = ()
    detail: dict[str, Any] = field(default_factory=dict)


def rules_version(settings: MatchingSettings) -> str:
    """Engine version and a fingerprint of the settings: tells which rules produced a stored match."""
    canonical = json.dumps(settings.model_dump(mode="json"), sort_keys=True)
    return f"{ENGINE_VERSION}-{hashlib.sha256(canonical.encode()).hexdigest()[:8]}"


_NameKey = tuple[NameWords, str]  # surname and first name; the father's name
_CONSONANTS = str.maketrans("hq", "gk", "aeiou")


class Matcher:
    """The voucher list prepared for searching: build it once, then call `match` for every subject."""

    def __init__(self, candidates: Iterable[Candidate], settings: MatchingSettings) -> None:
        self._settings = settings
        scope = [c for c in candidates if c.is_ours or settings.all_institutions]
        self._person = _group_people(scope)
        self._phones = {phone for c in scope for phone in c.phones}
        self._first_names = {c.name.first_key for c in scope}
        # Q1: everybody with these two words in the name, by father; the words behind a form that alike names
        # share. There are far fewer pairs of words than people, so likeness is worked out once per pair.
        self._namesakes: defaultdict[NameWords, defaultdict[str, list[Candidate]]] = defaultdict(
            lambda: defaultdict(list)
        )
        self._near: defaultdict[tuple[str, str], set[NameWords]] = defaultdict(set)
        self._alike_cache: dict[NameWords, list[tuple[float, NameWords]]] = {}
        self._closest_cache: dict[_NameKey, tuple[float, list[Candidate]]] = {}
        # Q2: added since D1, by first name and by phone. Q3: vouchers since D2, by first name and course.
        self._recent: defaultdict[str, list[Candidate]] = defaultdict(list)
        self._recent_by_phone: defaultdict[str, list[Candidate]] = defaultdict(list)
        self._recent_people: dict[str, int] = {}
        self._vouchers: defaultdict[tuple[str, int], list[Candidate]] = defaultdict(list)
        for c in scope:
            first = c.name.first_key
            if c.added_on and c.added_on >= settings.added_since:
                self._recent[first].append(c)
                for phone in c.phones:
                    self._recent_by_phone[phone].append(c)
            if c.voucher_on and c.voucher_on >= settings.voucher_since and c.course_id is not None:
                self._vouchers[first, c.course_id].append(c)
            if c.name.has_surname:
                words = _words(c.name)
                if words not in self._namesakes:
                    for form in _near_forms(words):
                        self._near[form].add(words)
                self._namesakes[words][c.name.middle_key].append(c)

    def match(self, subject: Subject) -> MatchResult:
        """The answer of the first rule that fits."""
        if subject.name.level == NameLevel.NONE:
            return MatchResult(False, flags=(MatchFlag.NO_NAME,), detail={"reason": NotFoundReason.NO_NAME})
        for rule in (self._q1, self._q2a, self._q2b, self._q3):
            if (found := rule(subject)) is not None:
                return found
        return self._not_found(subject)

    def _q1(self, subject: Subject) -> MatchResult | None:
        """The full name decides, without any date limit. A phone only helps to choose among namesakes."""
        if not subject.name.has_surname:
            return None
        similarity, closest = self._closest(subject.name)
        if similarity < self._settings.check_threshold:
            return None
        backed = [c for c in closest if _shares_phone(subject, c) or _same_father(subject, c)]
        return self._found(
            MatchRule.Q1,
            subject,
            closest,
            check=similarity < self._settings.exact_threshold,
            settled=self._count_people(backed) == 1,
            similarity=similarity,
        )

    def _q2a(self, subject: Subject) -> MatchResult | None:
        """Only a first name, but a recently added citizen has both the name and the phone.

        The phone speaks for this person, so the first name may have an ending or a slip, see `_q1`.
        """
        if subject.name.has_surname:
            return None
        scored = [
            (_first_name_likeness(subject.name, c.name), c)
            for phone in subject.phones
            for c in self._recent_by_phone.get(phone, ())
        ]
        best = max((likeness for likeness, _ in scored), default=0.0)
        if best < self._settings.check_threshold:
            return None
        fitting = [c for likeness, c in scored if likeness == best]
        check = best < self._settings.exact_threshold
        return self._found(MatchRule.Q2A, subject, fitting, check=check, limit="added_since")

    def _q2b(self, subject: Subject) -> MatchResult | None:
        """Only a first name, and a single person among the recently added citizens has it.

        The only Dilnoza of the list is seldom the Dilnoza who applied, so the answer needs a check.
        """
        first = subject.name.first_key
        if subject.name.has_surname or first not in self._recent:
            return None
        if first not in self._recent_people:
            self._recent_people[first] = self._count_people(self._recent[first])
        if self._recent_people[first] != 1:
            return None
        return self._found(MatchRule.Q2B, subject, self._recent[first], check=True, limit="added_since")

    def _q3(self, subject: Subject) -> MatchResult | None:
        """A fresh voucher for one of the chosen courses under the same first name.

        A full name that gets here belongs to somebody with another surname, and a first name alone proves
        little: without a common phone the answer needs a check.
        """
        settings, name = self._settings, subject.name
        if not settings.q3_enabled or (name.has_surname and settings.q3_only_incomplete):
            return None
        fitting = [
            c for course in subject.course_ids for c in self._vouchers.get((name.first_key, course), ())
        ]
        if not fitting:
            return None
        # Only a full name has a likeness: it tells the reader which of the two reasons for a check it is.
        similarity = self._closest(name)[0] if name.has_surname else None
        check = name.has_surname or not any(_shares_phone(subject, c) for c in fitting)
        return self._found(
            MatchRule.Q3, subject, fitting, check=check, similarity=similarity, limit="voucher_since"
        )

    def _found(
        self,
        rule: MatchRule,
        subject: Subject,
        fitting: Sequence[Candidate],
        *,
        check: bool = False,
        settled: bool = False,
        similarity: float | None = None,
        limit: str | None = None,
    ) -> MatchResult:
        """Choose one citizen among those who fit the rule equally well.

        `settled` tells that the choice between several people is backed by a phone or a patronymic.
        """
        chosen = min(fitting, key=lambda c: _preference(subject, c))
        others = self._count_people(fitting) - 1
        flags = [MatchFlag.CHECK] if check else []
        if others and not settled:
            flags.append(MatchFlag.MULTIPLE)
        detail: dict[str, Any] = {"others": others, "phone": _shares_phone(subject, chosen)}
        if similarity is not None:
            detail["similarity"] = similarity
        if limit is not None:
            detail["date"] = limit
        confidence = similarity if rule is MatchRule.Q1 else None
        return MatchResult(True, rule, chosen.id, confidence, tuple(flags), detail)

    def _not_found(self, subject: Subject) -> MatchResult:
        name = subject.name
        if not name.has_surname and name.first_key in self._recent:
            reason = NotFoundReason.SEVERAL_PEOPLE
        elif not name.has_surname and name.first_key in self._first_names:
            reason = NotFoundReason.NOT_RECENT
        elif not self._phones.isdisjoint(subject.phones):
            reason = NotFoundReason.ONLY_PHONE
        else:
            reason = NotFoundReason.NOT_LISTED
        detail: dict[str, Any] = {"reason": reason}
        if name.has_surname and (similarity := self._closest(name)[0]):
            detail["similarity"] = similarity
        return MatchResult(False, detail=detail)

    def _closest(self, name: ParsedName) -> tuple[float, list[Candidate]]:
        """The best similarity to this full name and everybody who reaches it; 0 when nobody comes near."""
        key = _words(name), name.middle_key
        if key not in self._closest_cache:
            best, closest = 0.0, list[Candidate]()
            for likeness, words in self._alike(key[0]):
                if round(likeness + SAME_FATHER_BONUS, 4) < best:
                    break  # the rest is less alike, and a common father does not make up for that
                for father, people in self._namesakes[words].items():
                    score = round(father_similarity(likeness, name.middle_key, father), 4)
                    if score > best:
                        best, closest = score, []
                    if score == best:
                        closest += people
            self._closest_cache[key] = best, closest
        return self._closest_cache[key]

    def _alike(self, words: NameWords) -> list[tuple[float, NameWords]]:
        """The words of other names that may be close to these, the most alike first."""
        if words not in self._alike_cache:
            near = {other for form in _near_forms(words) for other in self._near.get(form, ())}
            scored = [(words_similarity(words, other), other) for other in near]
            self._alike_cache[words] = sorted(scored, reverse=True)
        return self._alike_cache[words]

    def _count_people(self, candidates: Iterable[Candidate]) -> int:
        return len({self._person[c.id] for c in candidates})


def _words(name: ParsedName) -> NameWords:
    return name.last_key, name.first_key


def _first_name_likeness(a: ParsedName, b: ParsedName) -> float:
    return words_similarity(("", a.first_key), ("", b.first_key))


def _near_forms(words: NameWords) -> Iterator[tuple[str, str]]:
    """Alike names have at least one of these forms in common (see `name_similarity`).

    They lead to the few names worth comparing without a look at every namesake. Mostly one word is equal and
    the other one has a slip: a wrong, missing or extra letter and two swapped letters disappear when one
    letter is left out of each word, an added ending ("Dilnozaxon") keeps the first three letters. Russian
    spelling may change both words ("Gasanov Akram"), but not their consonants apart from h/g and q/k.
    """
    last, first = words
    for word, other in ((last, first), (first, last)):
        yield word, other
        yield word, other[:3] + "*"
        for i in range(len(other)):
            yield word, other[:i] + other[i + 1 :]
    low, high = sorted((last.translate(_CONSONANTS), first.translate(_CONSONANTS)))
    yield low, high


def _shares_phone(subject: Subject, candidate: Candidate) -> bool:
    return not subject.phones.isdisjoint(candidate.phones)


def _same_father(subject: Subject, candidate: Candidate) -> bool:
    return bool(subject.name.middle_key) and subject.name.middle_key == candidate.name.middle_key


def _preference(subject: Subject, candidate: Candidate) -> tuple[bool, bool, bool, int, int]:
    """Order among equally good citizens: phone, patronymic, course, the latest record, the lowest id."""
    return (
        not _shares_phone(subject, candidate),
        not _same_father(subject, candidate),
        candidate.course_id not in subject.course_ids,
        -candidate.added_on.toordinal() if candidate.added_on else 0,
        candidate.id,
    )


def _group_people(candidates: Iterable[Candidate]) -> dict[int, int]:
    """Candidate id -> person: rows of somebody who evidently applied twice get the same number.

    Evident means the same name key together with the same patronymic or a common phone; otherwise the
    rows belong to namesakes.
    """
    parent: dict[int, int] = {}
    first_with: dict[tuple[str, str], int] = {}

    def root(i: int) -> int:
        while parent[i] != i:
            i = parent[i]
        return i

    for candidate in candidates:
        parent[candidate.id] = candidate.id
        for trait in (candidate.name.middle_key, *candidate.phones):
            if trait:
                other = first_with.setdefault((candidate.name.key, trait), candidate.id)
                low, high = sorted((root(other), root(candidate.id)))
                parent[high] = low
    return {i: root(i) for i in parent}
