"""Which leads belong to a report. Every lead carries a letter, so a selection reads as a set of letters."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Lead, LeadEvent
from app.models.enums import LeadStatus, ParseState, SourceCode
from app.services.metrics.filters import (
    MAX_DAYS,
    UNKNOWN,
    Filters,
    answer_conditions,
    change,
    event_conditions,
    lead_conditions,
    nothing_arrived,
    share,
)
from tests.factories import (
    make_course,
    make_district,
    make_event,
    make_lead,
    make_operator,
    make_source,
    tashkent,
)

DAY = date(2026, 12, 22)


def _letters(db: Session, filters: Filters, **options: Any) -> str:
    query = select(Lead.external_id).where(*lead_conditions(filters, **options)).order_by(Lead.external_id)
    return "".join(db.scalars(query))


# ------------------------------------------------------------------------------------------- the value itself
def test_ids_are_kept_once_and_in_order() -> None:
    filters = Filters(DAY, DAY, course_ids=(7, 0, 7, 3))
    assert filters.course_ids == (0, 3, 7)
    assert filters == Filters(DAY, DAY, course_ids=(3, 7, 0))


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ({"last": DAY - timedelta(days=1)}, "ends before it starts"),
        ({"last": DAY + timedelta(days=MAX_DAYS)}, "longer than 3660 days"),
        ({"district_ids": (4, -1)}, "district_ids contains a negative id"),
        ({"source_ids": (UNKNOWN,)}, "source of a lead is always known"),
    ],
)
def test_impossible_filters_are_refused(values: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Filters(**{"first": DAY, "last": DAY, **values})


def test_longest_period_is_accepted() -> None:
    assert Filters(DAY, DAY + timedelta(days=MAX_DAYS - 1)).days == MAX_DAYS


@pytest.mark.parametrize(
    ("first", "last", "previous"),
    [
        ("2026-12-14", "2026-12-20", ("2026-12-07", "2026-12-13")),
        # Less than a week: the same days of the week before.
        ("2026-12-22", "2026-12-22", ("2026-12-15", "2026-12-15")),
        ("2026-12-21", "2026-12-22", ("2026-12-14", "2026-12-15")),
        ("2026-12-14", "2026-12-19", ("2026-12-07", "2026-12-12")),
        ("2026-12-14", "2026-12-21", ("2026-12-06", "2026-12-13")),  # eight days
        # December has 31 days: the period before it has 31 days as well, it is not "November".
        ("2026-12-01", "2026-12-31", ("2026-10-31", "2026-11-30")),
    ],
)
def test_period_to_compare_with(first: str, last: str, previous: tuple[str, str]) -> None:
    filters = Filters(date.fromisoformat(first), date.fromisoformat(last), course_ids=(3,), operator_ids=(5,))
    before = filters.previous()
    assert (before.first.isoformat(), before.last.isoformat()) == previous
    assert before.days == filters.days
    assert (before.course_ids, before.operator_ids) == ((3,), (5,))


@pytest.mark.parametrize(
    ("first", "last", "as_of", "until"),
    [
        # Tuesday 22 December, 15:00. A period of a week, a week that has just begun, a day.
        ("2026-12-16", "2026-12-22", "2026-12-22 15:00", "2026-12-15 15:00"),
        ("2026-12-21", "2026-12-22", "2026-12-22 15:00", "2026-12-15 15:00"),
        ("2026-12-22", "2026-12-22", "2026-12-22 15:00", "2026-12-15 15:00"),
        # The export is two days old: both periods stop two days before their end.
        ("2026-12-16", "2026-12-22", "2026-12-20 18:00", "2026-12-13 18:00"),
        # In Tashkent it is the 22nd already, in UTC still the 21st.
        ("2026-12-22", "2026-12-22", "2026-12-22 00:30", "2026-12-15 00:30"),
        # The period is over, or the data end before it: whole days.
        ("2026-12-14", "2026-12-20", "2026-12-21 09:00", None),
        ("2026-12-22", "2026-12-22", "2026-12-21 23:59", None),
        ("2026-12-16", "2026-12-22", None, None),
    ],
)
def test_like_is_compared_with_like(first: str, last: str, as_of: str | None, until: str | None) -> None:
    def moment(text: str | None) -> datetime | None:
        return tashkent(*text.split()) if text else None

    filters = Filters(date.fromisoformat(first), date.fromisoformat(last))
    before = filters.previous(moment(as_of))
    assert before.until == moment(until)
    assert (before.first, before.last) == (filters.previous().first, filters.previous().last)


def test_until_ends_leads_work_and_answers(db: Session) -> None:
    """It is part of the period: what happened at this very moment still counts."""
    early, late = tashkent(DAY, "10:00"), tashkent(DAY, "14:00")
    for name, received, answered in (("a", early, "12:00"), ("b", early, "12:01"), ("c", late, "14:30")):
        lead = make_lead(db, external_id=name, received_at=received)
        make_event(db, lead, occurred_at=tashkent(DAY, answered))
        lead.first_response_at = tashkent(DAY, answered)
    db.flush()
    noon = Filters(DAY, DAY, until=tashkent(DAY, "12:00"))
    assert _letters(db, noon) == "ab"
    work = select(Lead.external_id).join(LeadEvent, LeadEvent.lead_id == Lead.id)
    assert db.scalars(work.where(*event_conditions(noon))).all() == ["a"]
    assert db.scalars(select(Lead.external_id).where(*answer_conditions(noon))).all() == ["a"]
    assert _letters(db, Filters(DAY, DAY, until=late)) == "abc"


@pytest.mark.parametrize(
    ("part", "whole", "expected"),
    [(1, 4, 0.25), (0, 5, 0.0), (0, 0, None), (3, 0, None), (3, None, None), (None, 5, None)],
)
def test_share(part: int | None, whole: int | None, expected: float | None) -> None:
    assert share(part, whole) == expected


@pytest.mark.parametrize(
    ("current", "previous", "expected"),
    [
        (125, 100, 0.25),
        (75, 100, -0.25),
        (0, 40, -1.0),
        (40, 40, 0.0),
        (40, 0, None),  # there is no percentage of growth from nothing
        (40, None, None),
        (None, 40, None),
    ],
)
def test_change(current: int | None, previous: int | None, expected: float | None) -> None:
    assert change(current, previous) == expected


# ---------------------------------------------------------------------------------------------- the selection
def test_day_begins_and_ends_at_midnight_in_tashkent(db: Session) -> None:
    make_lead(db, external_id="a", received_at=tashkent("2026-12-21", "23:59"))  # 18:59 UTC of the same day
    make_lead(db, external_id="b", received_at=tashkent("2026-12-22", "00:00"))  # 19:00 UTC of the day before
    make_lead(db, external_id="c", received_at=tashkent("2026-12-22", "23:59"))
    make_lead(db, external_id="d", received_at=tashkent("2026-12-23", "00:00"))
    assert _letters(db, Filters(DAY, DAY)) == "bc"
    assert _letters(db, Filters(DAY - timedelta(days=1), DAY)) == "abc"
    assert _letters(db, Filters(DAY, DAY + timedelta(days=1))) == "bcd"


def test_course_district_and_source(db: Session) -> None:
    massaj, smm = make_course(db, "Massaj").id, make_course(db, "SMM").id
    yunusobod, chilonzor = make_district(db, "Yunusobod").id, make_district(db, "Chilonzor").id
    site = make_source(db, SourceCode.SITE).id
    make_lead(db, external_id="a", course_id=massaj, district_id=yunusobod)
    make_lead(db, external_id="b", course_id=massaj, district_id=chilonzor, source=SourceCode.SITE)
    make_lead(db, external_id="c", course_id=smm, district_id=yunusobod, source=SourceCode.SITE)
    make_lead(db, external_id="d", raw_course="ingliz tili", district_id=yunusobod)
    make_lead(db, external_id="e", course_id=smm, raw_district="metro oldi")

    def pick(**values: Any) -> str:
        return _letters(db, Filters(DAY, DAY, **values))

    assert pick() == "abcde"
    assert pick(course_ids=(massaj,)) == "ab"
    assert pick(course_ids=(massaj, smm)) == "abce"  # any of the listed courses
    assert pick(course_ids=(UNKNOWN,)) == "d"
    assert pick(course_ids=(massaj, UNKNOWN)) == "abd"
    assert pick(district_ids=(UNKNOWN,)) == "e"
    assert pick(source_ids=(site,)) == "bc"
    assert pick(course_ids=(massaj, smm), district_ids=(yunusobod,)) == "ac"  # both filters must fit
    assert pick(course_ids=(massaj, UNKNOWN), district_ids=(yunusobod,), source_ids=(site,)) == ""
    assert pick(course_ids=(999,)) == ""


def test_second_course_of_a_card_does_not_count(db: Session) -> None:
    massaj, smm = make_course(db, "Massaj").id, make_course(db, "SMM").id
    make_lead(db, external_id="a", course_id=massaj, extra_course_ids=[smm])
    assert _letters(db, Filters(DAY, DAY, course_ids=(smm,))) == ""


def test_operator_filter_needs_one_counted_event(db: Session) -> None:
    aziza, malika = make_operator(db, "Aziza"), make_operator(db, "Malika")
    owner = make_operator(db, "Rahbar", counts_in_reports=False)
    a, b, c, d = (make_lead(db, external_id=letter) for letter in "abcd")
    make_lead(db, external_id="e")  # nobody has touched it
    make_event(db, a, LeadStatus.KOTARMADI, operator=aziza)
    make_event(db, a, operator=malika)
    make_event(db, b, operator=malika, after=timedelta(days=40))  # the day of the event does not matter
    make_event(db, c)  # nobody knows who wrote it
    make_event(db, d, LeadStatus.KELADI, operator=owner)

    def pick(*operators: int) -> str:
        return _letters(db, Filters(DAY, DAY, operator_ids=operators))

    assert pick() == "abcde"
    assert pick(aziza.id) == "a"
    assert pick(malika.id) == "ab"
    assert pick(aziza.id, malika.id) == "ab"  # "a" is there once although both worked on it
    assert pick(UNKNOWN) == "c"
    assert pick(UNKNOWN, aziza.id) == "ac"
    assert pick(owner.id) == ""


def test_unrecognised_cards_are_selected_only_on_request(db: Session) -> None:
    make_lead(db, external_id="a")
    make_lead(db, external_id="b", parse_state=ParseState.PARTIAL)
    make_lead(db, external_id="c", parse_state=ParseState.UNRECOGNIZED)
    assert _letters(db, Filters(DAY, DAY)) == "ab"
    assert _letters(db, Filters(DAY, DAY), with_unrecognized=True) == "abc"


def test_empty_period_is_told_from_a_filter_without_leads(db: Session) -> None:
    make_lead(db, parse_state=ParseState.UNRECOGNIZED)
    assert not nothing_arrived(db, Filters(DAY, DAY))
    assert not nothing_arrived(db, Filters(DAY, DAY, course_ids=(999,)))
    assert nothing_arrived(db, Filters(DAY + timedelta(days=1), DAY + timedelta(days=9)))
