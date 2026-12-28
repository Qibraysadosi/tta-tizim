"""Matching against real rows: what is stored in `matches`, and when it is written again."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import Engine, event, select
from sqlalchemy.orm import Session

from app.core.chunks import chunked
from app.core.clock import utc_now
from app.models import Lead, Match, SheetEnrollment, VoucherCitizen
from app.models.enums import ParseState
from app.services.app_settings import MatchingSettings
from app.services.matching import Candidate, MatchSummary, Subject, recompute_matches, rules_version, service
from tests.factories import make_citizen, make_course, make_lead
from tests.matching.cases import CASES, Case
from tests.matching.helpers import (
    BUXGALTERIYA,
    CHECK,
    D1,
    D2,
    MASSAJ,
    MULTIPLE,
    NO_NAME,
    Q1,
    Q2A,
    Q2B,
    Q3,
    SMM,
    A,
    B,
    C,
    citizen,
    lead,
)

DEFAULTS = MatchingSettings()


@pytest.fixture(autouse=True)
def _courses(db: Session) -> None:
    for id_, name in ((MASSAJ, "Massaj"), (BUXGALTERIYA, "Buxgalteriya"), (SMM, "SMM")):
        make_course(db, name, id=id_)


def store_citizen(db: Session, who: Candidate, **values: Any) -> VoucherCitizen:
    return make_citizen(
        db,
        who.name.raw,
        id=who.id,
        phones=sorted(who.phones),
        course_id=who.course_id,
        added_on=who.added_on,
        voucher_on=who.voucher_on,
        is_ours=who.is_ours,
        **values,
    )


def _course_columns(who: Subject) -> dict[str, Any]:
    courses = sorted(who.course_ids)
    return {"course_id": courses[0] if courses else None, "extra_course_ids": courses[1:]}


def store_lead(db: Session, who: Subject, **values: Any) -> Lead:
    phones = sorted(who.phones)
    return make_lead(db, who.name.raw, id=who.id, phones=phones, **_course_columns(who), **values)


def store_sheet_row(db: Session, who: Subject, **values: Any) -> SheetEnrollment:
    row = SheetEnrollment(
        id=who.id,
        row_key=f"row-{who.id}",
        raw_name=who.name.raw,
        phones=sorted(who.phones),
        **_course_columns(who),
        **values,
    )
    db.add(row)
    db.flush()
    return row


def stored(db: Session) -> list[Match]:
    """Fresh rows of `matches`: leads first, then sheet rows, each by id."""
    rows = db.scalars(select(Match).execution_options(populate_existing=True))
    return sorted(rows, key=lambda row: (row.lead_id is None, row.lead_id or row.sheet_enrollment_id))


# --- the rules on real rows -----------------------------------------------------------------------------


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.number)
def test_s19_leads_and_sheet_rows_follow_the_same_rules(db: Session, case: Case) -> None:
    for who in case.citizens:
        store_citizen(db, who)
    for subject in case.subjects:
        store_lead(db, subject)
        store_sheet_row(db, subject)
    summary = recompute_matches(db, case.settings)
    ids = [subject.id for subject in case.subjects]
    rows = stored(db)
    assert sorted(row.lead_id for row in rows if row.lead_id) == ids
    assert sorted(row.sheet_enrollment_id for row in rows if row.sheet_enrollment_id) == ids
    for row in rows:
        assert (row.is_found, row.rule, row.citizen_id) == (bool(case.rule), case.rule, case.citizen_id)
        assert row.flags == list(case.flags)
        assert row.rules_version == rules_version(case.settings)
    assert summary.checked == summary.inserted == 2 * len(ids)
    assert summary.found == (2 * len(ids) if case.rule else 0)


def test_every_phone_and_every_course_of_a_lead_is_used(db: Session) -> None:
    for id_, (name, number, course) in enumerate((("Дилноза", A, MASSAJ), ("Малика", B, SMM)), 1):
        store_citizen(db, citizen(id_, f"Каримова {name}", number, added=D1))
        store_citizen(db, citizen(id_ + 2, f"Умарова {name}", course=course, voucher=D2))
    store_lead(db, lead("Dilnoza", A, B, id=1))
    store_lead(db, lead("Malika", A, B, id=2))
    store_lead(db, lead("Rahimova Dilnoza", courses=[MASSAJ, SMM], id=3))
    store_lead(db, lead("Rahimova Malika", courses=[MASSAJ, SMM], id=4))
    recompute_matches(db, DEFAULTS)
    answers = [(row.lead_id, row.rule, row.citizen_id) for row in stored(db)]
    assert answers == [(1, Q2A, 1), (2, Q2A, 2), (3, Q3, 3), (4, Q3, 4)]


def test_broken_phones_are_not_common_phones(db: Session) -> None:
    """Q2b would not mind, but "phone matched" must not come from two missing numbers."""
    store_citizen(db, citizen(1, "Каримова Дилноза", added=D1))
    row = store_lead(db, lead("Dilnoza", A))
    row.phones[0].e164, row.phones[0].is_valid = None, False
    recompute_matches(db, DEFAULTS)
    assert [(row.rule, row.detail["phone"]) for row in stored(db)] == [(Q2B, False)]


# --- the stored row -------------------------------------------------------------------------------------


def test_what_is_stored(db: Session) -> None:
    store_citizen(db, citizen(1, "Каримова Дилноза Алишер қизи"))
    store_citizen(db, citizen(2, "Каримова Дилноза Ботир қизи"))
    store_lead(db, lead("Karimiva Dilnoza", id=1))
    store_lead(db, lead("Karimova Nodira", id=2))
    before = utc_now()
    recompute_matches(db, DEFAULTS)
    found, missing = stored(db)
    assert (found.lead_id, found.sheet_enrollment_id, found.citizen_id) == (1, None, 1)
    assert (found.is_found, found.rule, found.flags) == (True, Q1, [CHECK, MULTIPLE])
    assert found.confidence == found.detail["similarity"] < 1
    assert found.detail["others"] == 1
    assert (missing.is_found, missing.rule, missing.citizen_id, missing.confidence) == (
        False,
        None,
        None,
        None,
    )
    assert (missing.flags, missing.detail) == ([], {"reason": "not_listed"})
    assert before <= found.computed_at == missing.computed_at <= utc_now()


def test_summary_counts_rules_and_flags(db: Session) -> None:
    store_citizen(db, citizen(1, "Каримова Дилноза", A, course=MASSAJ, added=D1, voucher=D1))
    store_citizen(db, citizen(2, "Раҳимова Малика", B, added=D1))
    store_citizen(db, citizen(3, "Раҳимова Малика", C, added=D1))
    people = ["Karimova Dilnoza", "Karimiva Dilnoza", "Rahimova Malika", "Umarova Dilnoza", "Nodira", ""]
    for id_, name in enumerate(people, 1):
        store_lead(db, lead(name, courses=[MASSAJ], id=id_))
    store_sheet_row(db, lead("Dilnoza"))
    store_sheet_row(db, lead("Dilnoza", A, id=2))
    assert recompute_matches(db, DEFAULTS) == MatchSummary(
        checked=8,
        found=6,
        rules=Counter({Q1: 3, Q2A: 1, Q2B: 1, Q3: 1}),
        flags=Counter({CHECK: 3, MULTIPLE: 1, NO_NAME: 1}),
        inserted=8,
    )


# --- repeated calculation -------------------------------------------------------------------------------


@pytest.fixture
def writes(engine: Engine) -> Iterable[list[str]]:
    """The table of every statement that has changed data, in the order they are executed."""
    seen: list[str] = []

    def remember(_conn: Any, cursor: Any, statement: str, *_: Any) -> None:
        written = re.match(r"(?:INSERT INTO|UPDATE|DELETE FROM) (\w+)", statement)
        if written and cursor.rowcount:
            seen.append(written[1])

    event.listen(engine, "after_cursor_execute", remember)
    yield seen
    event.remove(engine, "after_cursor_execute", remember)


def _three_people(db: Session) -> None:
    store_citizen(db, citizen(1, "Каримова Дилноза", course=MASSAJ, added=D1, voucher=D1))
    store_lead(db, lead("Karimova Dilnoza", id=1))
    store_lead(db, lead("Umarova Dilnoza", courses=[MASSAJ], id=2))
    store_sheet_row(db, lead("Dilnoza", id=1))


def test_unchanged_answers_are_not_written_again(db: Session, writes: list[str]) -> None:
    _three_people(db)
    recompute_matches(db, DEFAULTS)
    first = [(row.id, row.computed_at) for row in stored(db)]
    writes.clear()
    summary = recompute_matches(db, DEFAULTS)
    assert (summary.checked, summary.found) == (3, 3)
    assert (summary.inserted, summary.updated, summary.deleted) == (0, 0, 0)
    assert writes == []
    assert [(row.id, row.computed_at) for row in stored(db)] == first


def test_only_changed_answers_are_written_and_only_in_matches(db: Session, writes: list[str]) -> None:
    _three_people(db)
    recompute_matches(db, DEFAULTS)
    ids = [row.id for row in stored(db)]
    old = utc_now() - timedelta(days=1)
    for row in stored(db):
        row.computed_at = old
    store_citizen(db, citizen(2, "Умарова Дилноза"))
    writes.clear()
    summary = recompute_matches(db, DEFAULTS)
    assert (summary.inserted, summary.updated, summary.deleted) == (0, 1, 0)
    assert writes == ["matches"]
    rows = stored(db)
    assert [row.id for row in rows] == ids
    assert [(row.rule, row.citizen_id) for row in rows] == [(Q1, 1), (Q1, 2), (Q2B, 1)]
    assert [row.computed_at == old for row in rows] == [True, False, True]


def test_new_settings_reach_every_row(db: Session) -> None:
    """Even equal answers are stamped again: the version tells which rules a row was checked with."""
    _three_people(db)
    recompute_matches(db, DEFAULTS)
    stricter = MatchingSettings(q3_only_incomplete=True)
    summary = recompute_matches(db, stricter)
    assert (summary.inserted, summary.updated, summary.deleted) == (0, 3, 0)
    rows = stored(db)
    assert [row.rule for row in rows] == [Q1, None, Q2B]
    assert {row.rules_version for row in rows} == {rules_version(stricter)}


def test_a_deleted_citizen_is_no_longer_found(db: Session) -> None:
    _three_people(db)
    recompute_matches(db, DEFAULTS)
    db.delete(db.get_one(VoucherCitizen, 1))
    db.flush()
    summary = recompute_matches(db, DEFAULTS)
    assert (summary.found, summary.updated) == (0, 3)
    assert {(row.is_found, row.citizen_id) for row in stored(db)} == {(False, None)}


def test_a_citizen_who_left_the_voucher_list_is_no_longer_found(db: Session) -> None:
    _three_people(db)
    recompute_matches(db, DEFAULTS)
    db.get_one(VoucherCitizen, 1).is_active = False
    summary = recompute_matches(db, DEFAULTS)
    assert (summary.found, summary.updated) == (0, 3)
    assert {(row.is_found, row.citizen_id) for row in stored(db)} == {(False, None)}


def test_an_old_record_does_not_stand_in_the_way_of_the_current_one(db: Session) -> None:
    """The same person came back under a new application: neither ambiguous nor tied to the dead record."""
    store_citizen(db, citizen(1, "Каримова Дилноза", A, added=D1), is_active=False)
    store_citizen(db, citizen(2, "Каримова Дилноза", B, added=D1))
    store_lead(db, lead("Karimova Dilnoza", A, id=1))
    store_lead(db, lead("Dilnoza", A, id=2))
    recompute_matches(db, DEFAULTS)
    assert [(row.rule, row.citizen_id, row.flags) for row in stored(db)] == [(Q1, 2, []), (Q2B, 2, [CHECK])]


def test_rows_that_left_the_sheet_lose_their_match(db: Session) -> None:
    _three_people(db)
    store_sheet_row(db, lead("Karimova Dilnoza", id=2), is_active=False)
    assert recompute_matches(db, DEFAULTS).checked == 3
    db.get_one(SheetEnrollment, 1).is_active = False
    summary = recompute_matches(db, DEFAULTS)
    assert (summary.checked, summary.updated, summary.deleted) == (2, 0, 1)
    assert [row.sheet_enrollment_id for row in stored(db)] == [None, None]


def test_unrecognised_cards_take_no_part(db: Session) -> None:
    store_citizen(db, citizen(1, "Каримова Дилноза"))
    store_lead(db, lead("Karimova Dilnoza", id=1), parse_state=ParseState.UNRECOGNIZED)
    card = store_lead(db, lead("Karimova Dilnoza", id=2), parse_state=ParseState.PARTIAL)
    recompute_matches(db, DEFAULTS)
    assert [row.lead_id for row in stored(db)] == [2]
    card.parse_state = ParseState.UNRECOGNIZED  # the channel post was edited into something else
    summary = recompute_matches(db, DEFAULTS)
    assert (summary.checked, summary.deleted, stored(db)) == (0, 1, [])


# --- scope ----------------------------------------------------------------------------------------------


def test_only_the_given_leads_and_rows_are_checked(db: Session) -> None:
    store_citizen(db, citizen(1, "Каримова Дилноза"))
    for id_ in (1, 2, 3):
        store_lead(db, lead("Karimova Dilnoza", id=id_))
        store_sheet_row(db, lead("Karimova Dilnoza", id=id_))

    def checked(**scope: list[int]) -> list[tuple[int | None, int | None]]:
        recompute_matches(db, DEFAULTS, **scope)
        rows = [(row.lead_id, row.sheet_enrollment_id) for row in stored(db)]
        db.rollback()
        return rows

    db.commit()
    assert checked(lead_ids=[3, 1, 3]) == [(1, None), (3, None)]
    assert checked(sheet_ids=[2]) == [(None, 2)]
    assert checked(lead_ids=[2], sheet_ids=[3]) == [(2, None), (None, 3)]
    assert checked(lead_ids=[], sheet_ids=[]) == []
    assert checked(lead_ids=[99]) == []
    assert len(checked()) == 6


def test_long_lists_are_processed_in_parts(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "chunked", lambda ids: chunked(ids, 2))
    store_citizen(db, citizen(1, "Каримова Дилноза"))
    for id_ in range(1, 6):
        store_lead(db, lead("Karimova Dilnoza", id=id_))
    assert recompute_matches(db, DEFAULTS).inserted == 5
    assert recompute_matches(db, DEFAULTS).updated == 0
    assert [row.lead_id for row in stored(db)] == [1, 2, 3, 4, 5]
    assert recompute_matches(db, DEFAULTS, lead_ids=[5, 5, 5]).checked == 1


@pytest.mark.parametrize("size", [1, 2, 3, 4, 5, 6])
def test_no_row_falls_between_two_portions(db: Session, monkeypatch: pytest.MonkeyPatch, size: int) -> None:
    monkeypatch.setattr(service, "SQL_CHUNK", size)
    store_citizen(db, citizen(1, "Каримова Дилноза"))
    ids = [2, 3, 7, 8, 20]
    leads = {id_: store_lead(db, lead("Karimova Dilnoza", id=id_)) for id_ in ids}
    for id_ in ids:
        store_sheet_row(db, lead("Karimova Dilnoza", id=id_))
    summary = recompute_matches(db, DEFAULTS)
    assert (summary.checked, summary.inserted) == (10, 10)
    assert [row.lead_id or row.sheet_enrollment_id for row in stored(db)] == ids + ids
    assert recompute_matches(db, DEFAULTS).updated == 0
    leads[7].parse_state = ParseState.UNRECOGNIZED
    assert recompute_matches(db, DEFAULTS).deleted == 1


def test_an_empty_database(db: Session) -> None:
    assert recompute_matches(db, DEFAULTS) == MatchSummary()


def test_the_caller_decides_about_the_commit(db: Session) -> None:
    _three_people(db)
    db.commit()
    recompute_matches(db, DEFAULTS)
    db.rollback()
    assert stored(db) == []
