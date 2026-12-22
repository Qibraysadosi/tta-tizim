"""Short builders for the matching engine: a test states only what matters to it.

Names are invented, phones are from the non-existent +998 00 range.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta
from typing import Any

from app.models.enums import MatchFlag, MatchRule
from app.services.app_settings import MatchingSettings
from app.services.matching import Candidate, Matcher, MatchResult, Subject
from app.services.normalize import parse_name
from tests.factories import phone

A, B, C = phone(1), phone(2), phone(3)
D1, D2 = date(2026, 8, 1), date(2026, 7, 15)  # the limits of Q2 and Q3 in TZ appendix C
DAY = timedelta(days=1)
MASSAJ, BUXGALTERIYA, SMM = 1, 2, 3

Q1, Q2A, Q2B, Q3 = MatchRule
CHECK, MULTIPLE, NO_NAME = MatchFlag


def lead(name: str, *phones: str, courses: Iterable[int] = (), id: int = 1) -> Subject:
    return Subject(id, parse_name(name), frozenset(phones), frozenset(courses))


def citizen(
    id: int,
    name: str,
    *phones: str,
    course: int | None = None,
    added: date | None = None,
    voucher: date | None = None,
    ours: bool = True,
) -> Candidate:
    return Candidate(id, parse_name(name), frozenset(phones), course, added, voucher, ours)


def match(subject: Subject, citizens: Iterable[Candidate], **settings: Any) -> MatchResult:
    return Matcher(citizens, MatchingSettings(**settings)).match(subject)
