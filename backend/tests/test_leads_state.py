from __future__ import annotations

from datetime import timedelta
from itertools import permutations

import pytest
from sqlalchemy.orm import Session

from app.models import Lead
from app.models.enums import EventKind, LeadStatus
from app.services.app_settings import AppSettings
from app.services.leads_state import refresh_leads
from app.services.metrics.filters import Filters
from app.services.metrics.leads import StatusCounts
from app.services.metrics.operators import operator_table
from tests.factories import make_event, make_lead, make_operator, tashkent

SETTINGS = AppSettings()


def _refresh(db: Session, lead: Lead) -> Lead:
    refresh_leads(db, SETTINGS)
    db.refresh(lead)
    return lead


def test_untouched_lead_has_no_status_and_no_response(db: Session) -> None:
    lead = _refresh(db, make_lead(db))
    assert (lead.current_status, lead.first_response_at, lead.events_count) == (None, None, 0)


def test_latest_reaction_wins_when_times_are_known(db: Session) -> None:
    aziza, malika = make_operator(db, "Aziza"), make_operator(db, "Malika")
    lead = make_lead(db, received_at=tashkent("2026-12-22", "10:00"))
    make_event(db, lead, LeadStatus.KOTARMADI, after=timedelta(minutes=20), operator=aziza)
    make_event(db, lead, after=timedelta(minutes=25), operator=aziza, text="2 marta qildim")
    make_event(db, lead, LeadStatus.KELADI, after=timedelta(hours=3), operator=malika)
    _refresh(db, lead)
    assert lead.current_status == LeadStatus.KELADI
    assert lead.current_status_at == tashkent("2026-12-22", "13:00")
    assert lead.status_operator_id == malika.id
    assert lead.responder_id == aziza.id
    assert (lead.first_response_sec, lead.first_response_work_sec) == (20 * 60, 20 * 60)
    assert (lead.events_count, lead.comments_count) == (3, 1)


def test_work_seconds_skip_the_night(db: Session) -> None:
    lead = make_lead(db, received_at=tashkent("2026-12-22", "20:00"))
    make_event(db, lead, occurred_at=tashkent("2026-12-23", "09:10"))
    _refresh(db, lead)
    assert lead.first_response_sec == (13 * 60 + 10) * 60
    assert lead.first_response_work_sec == 10 * 60


def test_estimated_times_fall_back_to_status_priority(db: Session) -> None:
    lead = make_lead(db)
    make_event(db, lead, LeadStatus.KELADI, after=timedelta(0), time_estimated=True)
    make_event(db, lead, LeadStatus.KOTARMADI, after=timedelta(hours=1), time_estimated=True)
    _refresh(db, lead)
    assert lead.current_status == LeadStatus.KELADI
    assert lead.first_response_at is None  # the moment of the answer is unknown, not zero
    assert lead.events_count == 2


@pytest.mark.parametrize("statuses", list(permutations((LeadStatus.KELADI, LeadStatus.KOTARMADI))))
def test_two_reactions_in_the_same_second_follow_the_order_of_statuses(
    db: Session, statuses: tuple[LeadStatus, ...]
) -> None:
    """Whichever is stored first. The lead and the table of the operators must not tell two stories."""
    aziza, lead = make_operator(db), make_lead(db)
    for status in statuses:
        make_event(db, lead, status, operator=aziza)
    refresh_leads(db, SETTINGS)
    db.refresh(lead)
    assert lead.current_status == LeadStatus.KELADI
    day = Filters(lead.received_day, lead.received_day)
    total = operator_table(db, day, SETTINGS).total
    assert total is not None
    assert total.statuses == StatusCounts(keladi=1)


def test_known_comment_time_is_the_first_response_even_next_to_estimated_reactions(db: Session) -> None:
    operator = make_operator(db)
    lead = make_lead(db)
    make_event(db, lead, LeadStatus.KELADI, after=timedelta(0), time_estimated=True)
    make_event(db, lead, after=timedelta(minutes=45), operator=operator, text="ertaga keladi")
    _refresh(db, lead)
    assert lead.first_response_sec == 45 * 60
    assert lead.responder_id == operator.id


def test_removed_reaction_stays_in_history_but_not_in_the_status(db: Session) -> None:
    lead = make_lead(db)
    make_event(db, lead, LeadStatus.KELADI, removed_at=tashkent("2026-12-23"))
    _refresh(db, lead)
    assert lead.current_status is None
    assert lead.events_count == 1


def test_operators_not_counted_in_reports_are_ignored(db: Session) -> None:
    owner = make_operator(db, "Rahbar", counts_in_reports=False)
    lead = make_lead(db)
    make_event(db, lead, LeadStatus.KELADI, operator=owner)
    _refresh(db, lead)
    assert (lead.current_status, lead.events_count, lead.responder_id) == (None, 0, None)


def test_event_before_the_lead_counts_as_an_instant_answer(db: Session) -> None:
    lead = make_lead(db)
    make_event(db, lead, after=timedelta(minutes=-5), kind=EventKind.COMMENT)
    _refresh(db, lead)
    assert (lead.first_response_sec, lead.first_response_at) == (0, lead.received_at)


def test_refresh_reports_only_real_changes_and_respects_the_id_list(db: Session) -> None:
    first, second = make_lead(db), make_lead(db)
    make_event(db, first)
    make_event(db, second)
    assert refresh_leads(db, SETTINGS, [first.id]) == 1
    assert refresh_leads(db, SETTINGS) == 1
    assert refresh_leads(db, SETTINGS) == 0
