"""Two working days of a call centre, worked out by hand.

lead  arrived        course  what happened (Tashkent time; the period is 14-15 December, Monday and Tuesday)
a     Sun 13  20:00  Massaj  14, 09:20 Aziza "ko'tarmadi"; 15, 11:00 Aziza "keladi"
b     Mon 14  10:00  Massaj  14, 10:05 the owner "keladi"; 14, 10:10 Aziza writes; 14, 12:00 Malika "rad etdi"
c     Mon 14  17:30  SMM     14, 17:50 Malika "keladi", taken off later; 15, 09:30 Malika writes
d     Tue 15  09:00  SMM     15, 09:05 somebody writes; 15, 10:00 Aziza "o'ylayapti"; 16, 00:00 Aziza "keladi"
e     Tue 15  23:50  SMM     16, 00:00 Malika writes
u     an unreadable card with a comment by Aziza on the 14th

First answers, calendar / working seconds: a 48 000 / 1 200 and b 600 / 600 by Aziza, c 1 200 / 1 200 by
Malika, d 300 / 300 by nobody knows whom, e 600 / 0 by Malika, but on the 16th.
"""

from __future__ import annotations

from dataclasses import astuple, replace
from datetime import date, timedelta
from typing import NamedTuple

import pytest
from sqlalchemy.orm import Session

from app.models.enums import EventKind, LeadStatus, ParseState
from app.services.app_settings import AppSettings, StatusMapSettings
from app.services.leads_state import refresh_leads
from app.services.metrics.filters import UNKNOWN, Filters
from app.services.metrics.leads import StatusCounts
from app.services.metrics.operators import Work, WorkDay, operator_days, operator_table
from tests.factories import make_course, make_event, make_lead, make_operator, tashkent

SETTINGS = AppSettings()
MONDAY, TUESDAY, WEDNESDAY = (date(2026, 12, day) for day in (14, 15, 16))
PERIOD = Filters(MONDAY, TUESDAY)


class Team(NamedTuple):
    aziza: int
    malika: int
    owner: int
    massaj: int
    smm: int


@pytest.fixture
def team(db: Session) -> Team:
    aziza, malika = make_operator(db, "Aziza"), make_operator(db, "Malika")
    owner = make_operator(db, "Rahbar", counts_in_reports=False)
    massaj, smm = make_course(db, "Massaj").id, make_course(db, "SMM").id
    a = make_lead(db, received_at=tashkent("2026-12-13", "20:00"), course_id=massaj)
    b = make_lead(db, received_at=tashkent(MONDAY, "10:00"), course_id=massaj)
    c = make_lead(db, received_at=tashkent(MONDAY, "17:30"), course_id=smm)
    d = make_lead(db, received_at=tashkent(TUESDAY, "09:00"), course_id=smm)
    e = make_lead(db, received_at=tashkent(TUESDAY, "23:50"), course_id=smm)
    u = make_lead(db, received_at=tashkent(MONDAY, "10:00"), parse_state=ParseState.UNRECOGNIZED)
    make_event(db, a, LeadStatus.KOTARMADI, operator=aziza, occurred_at=tashkent(MONDAY, "09:20"))
    make_event(db, a, LeadStatus.KELADI, operator=aziza, occurred_at=tashkent(TUESDAY, "11:00"))
    make_event(db, b, LeadStatus.KELADI, operator=owner, occurred_at=tashkent(MONDAY, "10:05"))
    make_event(db, b, operator=aziza, occurred_at=tashkent(MONDAY, "10:10"))
    make_event(db, b, LeadStatus.RAD_ETDI, operator=malika, occurred_at=tashkent(MONDAY, "12:00"))
    make_event(
        db,
        c,
        LeadStatus.KELADI,
        operator=malika,
        occurred_at=tashkent(MONDAY, "17:50"),
        removed_at=tashkent(TUESDAY, "09:00"),
    )
    make_event(db, c, operator=malika, occurred_at=tashkent(TUESDAY, "09:30"))
    make_event(db, d, occurred_at=tashkent(TUESDAY, "09:05"))
    make_event(db, d, LeadStatus.OYLAYAPTI, operator=aziza, occurred_at=tashkent(TUESDAY, "10:00"))
    make_event(db, d, LeadStatus.KELADI, operator=aziza, occurred_at=tashkent(WEDNESDAY, "00:00"))
    make_event(db, e, operator=malika, occurred_at=tashkent(WEDNESDAY, "00:00"))
    make_event(db, u, operator=aziza, occurred_at=tashkent(MONDAY, "11:00"))
    refresh_leads(db, SETTINGS)
    return Team(aziza.id, malika.id, owner.id, massaj, smm)


def _table(db: Session, filters: Filters) -> tuple[dict[int | None, Work], Work]:
    table = operator_table(db, filters, SETTINGS)
    assert table.total is not None
    for work in [*(row.work for row in table.rows), table.total]:
        assert sum(astuple(work.statuses)) == work.handled
    return {row.operator_id: row.work for row in table.rows}, table.total


def test_work_of_every_operator(db: Session, team: Team) -> None:
    works, _ = _table(db, PERIOD)
    assert list(works) == [team.aziza, team.malika, None]  # most leads first, the unknown operator last

    aziza = works[team.aziza]
    # a ended with "keladi"; b got only a comment; the "keladi" of d came after the period
    assert (aziza.handled, aziza.comments) == (3, 1)
    assert aziza.statuses == StatusCounts(keladi=1, oylayapti=1, no_status=1)
    malika = works[team.malika]
    assert (malika.handled, malika.comments) == (2, 1)
    assert malika.statuses == StatusCounts(rad_etdi=1, no_status=1)  # the "keladi" of c was taken off
    unknown = works[None]
    assert (unknown.handled, unknown.comments, unknown.statuses) == (1, 1, StatusCounts(no_status=1))


def test_answer_times_belong_to_the_first_who_answered(db: Session, team: Team) -> None:
    works, _ = _table(db, PERIOD)
    aziza = works[team.aziza].response
    assert aziza.leads == 2  # a and b
    assert astuple(aziza.calendar) == pytest.approx((24_300, 24_300, 43_260))  # 600 + 0.9 * 47 400
    assert astuple(aziza.working) == pytest.approx((900, 900, 1_140))  # 600 + 0.9 * 600
    malika = works[team.malika].response
    assert (malika.leads, malika.calendar.average, malika.working.median) == (1, 1_200, 1_200)  # c, not e
    unknown = works[None].response
    assert (unknown.leads, unknown.calendar.average) == (1, 300)  # d


def test_total_counts_every_lead_once(db: Session, team: Team) -> None:
    _, total = _table(db, PERIOD)
    assert (total.handled, total.comments) == (4, 3)  # 3 + 2 + 1 = 6 pairs, but only the leads a, b, c, d
    # a "keladi", b "rad etdi" by Malika, c nothing that still stands, d "o'ylayapti"
    assert total.statuses == StatusCounts(keladi=1, rad_etdi=1, oylayapti=1, no_status=1)
    assert total.response.leads == 4
    # 300 + 600 + 1 200 + 48 000 = 50 100, / 4; (600 + 1 200) / 2; position 2.7: 1 200 + 0.7 * 46 800
    assert astuple(total.response.calendar) == pytest.approx((12_525, 900, 33_960))
    # 300 + 600 + 1 200 + 1 200 = 3 300, / 4
    assert astuple(total.response.working) == pytest.approx((825, 900, 1_200))


def test_filters_choose_operators_and_leads(db: Session, team: Team) -> None:
    works, total = _table(db, replace(PERIOD, operator_ids=(team.aziza,)))
    assert list(works) == [team.aziza]
    assert total == works[team.aziza]
    assert total.handled == 3

    works, total = _table(db, replace(PERIOD, operator_ids=(UNKNOWN, team.malika)))
    assert {operator: work.handled for operator, work in works.items()} == {team.malika: 2, None: 1}
    assert total.handled == 3  # b, c and d
    assert total.response.leads == 2  # c and d

    works, total = _table(db, replace(PERIOD, course_ids=(team.massaj,)))
    assert {operator: work.handled for operator, work in works.items()} == {team.aziza: 2, team.malika: 1}
    assert (total.handled, total.response.leads) == (2, 2)  # a and b


def test_operator_who_is_not_counted_has_no_row(db: Session, team: Team) -> None:
    works, _ = _table(db, PERIOD)
    assert team.owner not in works
    works, total = _table(db, replace(PERIOD, operator_ids=(team.owner,)))
    assert works == {}
    assert (total.handled, total.comments, total.response.leads) == (0, 0, 0)
    assert total.response.calendar.average is None


def test_period_ends_at_midnight(db: Session, team: Team) -> None:
    works, total = _table(db, Filters(WEDNESDAY, WEDNESDAY))
    assert works[team.aziza].statuses == StatusCounts(keladi=1)  # d
    assert works[team.aziza].response.leads == 0  # somebody else had answered d first
    assert works[team.malika].response.leads == 1  # e
    assert (total.response.calendar.median, total.response.working.median) == (600, 0)


def test_period_without_work_is_unknown(db: Session, team: Team) -> None:
    january = Filters(date(2026, 1, 1), date(2026, 1, 31))
    table = operator_table(db, january, SETTINGS)
    assert (table.rows, table.total) == ((), None)
    assert operator_days(db, january, SETTINGS) == []


# ------------------------------------------------------------------------------------------------ day by day
def test_days_of_the_whole_team(db: Session, team: Team) -> None:
    days = operator_days(db, Filters(date(2026, 12, 13), WEDNESDAY), SETTINGS)
    assert days == [
        WorkDay(date(2026, 12, 13), 0, StatusCounts()),
        WorkDay(MONDAY, 3, StatusCounts(kotarmadi=1, rad_etdi=1, no_status=1)),  # a, b, c
        WorkDay(TUESDAY, 3, StatusCounts(keladi=1, oylayapti=1, no_status=1)),  # a, d, c
        WorkDay(WEDNESDAY, 2, StatusCounts(keladi=1, no_status=1)),  # d, e
    ]


def test_days_of_one_operator_with_another_filter(db: Session, team: Team) -> None:
    aziza = replace(PERIOD, operator_ids=(team.aziza,), course_ids=(team.massaj, team.smm))
    assert operator_days(db, aziza, SETTINGS) == [
        WorkDay(MONDAY, 2, StatusCounts(kotarmadi=1, no_status=1)),  # a, b
        WorkDay(TUESDAY, 2, StatusCounts(keladi=1, oylayapti=1)),  # a again, d
    ]
    nobody = operator_days(db, replace(PERIOD, course_ids=(999,)), SETTINGS)
    assert [day.handled for day in nobody] == [0, 0]  # others did work on these days: a real zero


# ------------------------------------------------------------------------------------- several reactions
def _own_status(db: Session, settings: AppSettings) -> StatusCounts:
    table = operator_table(db, Filters(date(2026, 12, 22), date(2026, 12, 22)), settings)
    assert table.total is not None
    assert table.total.statuses == table.rows[0].work.statuses
    return table.total.statuses


def test_order_of_statuses_decides_when_a_time_is_only_a_guess(db: Session) -> None:
    """The same rule as for the current status of the lead, so that both always tell the same story."""
    aziza, lead = make_operator(db, "Aziza"), make_lead(db)
    make_event(db, lead, LeadStatus.RAD_ETDI, operator=aziza, after=timedelta(0), time_estimated=True)
    make_event(db, lead, LeadStatus.KOTARMADI, operator=aziza, after=timedelta(hours=2))
    refresh_leads(db, SETTINGS)
    db.refresh(lead)
    assert _own_status(db, SETTINGS) == StatusCounts(rad_etdi=1)
    assert lead.current_status == LeadStatus.RAD_ETDI

    order = [LeadStatus.KOTARMADI, *(s for s in SETTINGS.status_map.priority if s != LeadStatus.KOTARMADI)]
    changed = SETTINGS.model_copy(update={"status_map": StatusMapSettings(priority=order)})
    assert _own_status(db, changed) == StatusCounts(kotarmadi=1)


def test_only_reactions_that_still_stand_decide(db: Session) -> None:
    """A removed reaction and comments have no say, neither by their status nor by their guessed times."""
    aziza, lead = make_operator(db, "Aziza"), make_lead(db)
    gone = tashkent("2026-12-22", "18:00")
    make_event(
        db, lead, LeadStatus.KELADI, operator=aziza, time_estimated=True, removed_at=gone, after=timedelta(0)
    )
    make_event(db, lead, operator=aziza, time_estimated=True)
    make_event(db, lead, LeadStatus.OYLAYAPTI, operator=aziza, after=timedelta(hours=1))
    make_event(db, lead, LeadStatus.KOTARMADI, operator=aziza, after=timedelta(hours=2))
    make_event(db, lead, LeadStatus.KELADI, operator=aziza, kind=EventKind.COMMENT, after=timedelta(hours=3))
    assert _own_status(db, SETTINGS) == StatusCounts(kotarmadi=1)


def test_unknown_operator_stays_last_even_with_most_of_the_work(db: Session) -> None:
    aziza, malika = make_operator(db, "Aziza"), make_operator(db, "Malika")
    for operator in (None, None, None, aziza, malika, malika):
        make_event(db, make_lead(db), operator=operator)
    table = operator_table(db, Filters(date(2026, 12, 22), date(2026, 12, 22)), SETTINGS)
    handled = [(row.operator_id, row.work.handled) for row in table.rows]
    assert handled == [(malika.id, 2), (aziza.id, 1), (None, 3)]


def test_unknown_emoji_is_work_without_a_status(db: Session) -> None:
    lead = make_lead(db)
    make_event(db, lead, kind=EventKind.REACTION, operator=make_operator(db), emoji="🎉")
    table = operator_table(db, Filters(date(2026, 12, 22), date(2026, 12, 22)), SETTINGS)
    assert table.total is not None
    assert (table.total.handled, table.total.comments) == (1, 0)
    assert table.total.statuses == StatusCounts(no_status=1)
