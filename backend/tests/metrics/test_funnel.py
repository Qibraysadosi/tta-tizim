"""The funnel of ten leads, worked out by hand.

lead  course  touched  status      citizen in the voucher list   own conditions met            furthest stage
1     Massaj  no       –           –                             lead                          lead
2     Massaj  yes      –           –                             processed                     processed
3     Massaj  yes      ko'tarmadi  –                             processed                     processed
4     Massaj  yes      keladi      –                             processed, keladi             keladi
5     Massaj  yes      keladi      –                             processed, keladi             keladi
6     Massaj  yes      keladi      berilgan                      processed, keladi, voucher    voucher
7     SMM     yes      ko'tarmadi  ariza                         processed, voucher            voucher
8     SMM     no       –           o'qiyapti                     voucher, studying             studying
9     SMM     yes      keladi      tugatgan                      all                           finished
10    –       yes      rad etdi    gone from the latest list     processed                     processed
"""

from __future__ import annotations

from datetime import date
from typing import NamedTuple

import pytest
from sqlalchemy.orm import Session

from app.models.enums import LeadStatus, ParseState, VoucherStatus
from app.services.metrics.filters import UNKNOWN, Filters, GroupBy
from app.services.metrics.funnel import Funnel, Stage, funnel, funnel_by
from tests.factories import make_citizen, make_course, make_event, make_lead, make_match, tashkent

DAY = date(2026, 12, 22)
TODAY = Filters(DAY, DAY)


class Courses(NamedTuple):
    massaj: int
    smm: int


@pytest.fixture
def courses(db: Session) -> Courses:
    massaj, smm = make_course(db, "Massaj").id, make_course(db, "SMM").id
    keladi, kotarmadi = LeadStatus.KELADI, LeadStatus.KOTARMADI
    rows: list[tuple[int | None, int, LeadStatus | None, VoucherStatus | None]] = [
        (massaj, 0, None, None),
        (massaj, 1, None, None),
        (massaj, 2, kotarmadi, None),
        (massaj, 1, keladi, None),
        (massaj, 1, keladi, None),
        (massaj, 1, keladi, VoucherStatus.BERILGAN),
        (smm, 1, kotarmadi, VoucherStatus.ARIZA),
        (smm, 0, None, VoucherStatus.OQIYAPTI),
        (smm, 1, keladi, VoucherStatus.TUGATGAN),
    ]
    for course, events, status, voucher in rows:
        lead = make_lead(db, course_id=course, events_count=events, current_status=status)
        make_match(db, lead, make_citizen(db, status_code=voucher) if voucher else None)
    tenth = make_lead(db, events_count=1, current_status=LeadStatus.RAD_ETDI)
    make_match(db, tenth, make_citizen(db, status_code=VoucherStatus.TUGATGAN, is_active=False))
    make_lead(db, events_count=1, parse_state=ParseState.UNRECOGNIZED)
    later = tashkent("2026-12-23", "00:00")
    make_event(db, make_lead(db, events_count=1, current_status=keladi, received_at=later))
    return Courses(massaj, smm)


def _numbers(stages: Funnel) -> list[tuple[int | None, int | None]]:
    assert [stage.stage for stage in stages] == list(Stage)
    return [(stage.count, stage.direct) for stage in stages]


def test_funnel_of_a_day(db: Session, courses: Courses) -> None:
    stages = funnel(db, TODAY)
    assert stages is not None
    assert _numbers(stages) == [
        (10, 10),
        (9, 8),  # all but lead 1; lead 8 was never touched here, but somebody who studies has been reached
        (6, 4),  # 4 5 6 9 have the status; 7 and 8 are further already
        (4, 4),  # 6 7 8 9
        (2, 2),  # 8 9
        (1, 1),  # 9
    ]
    assert [stage.step_share for stage in stages] == [None, 9 / 10, 6 / 9, 4 / 6, 2 / 4, 1 / 2]
    assert [stage.total_share for stage in stages] == [1.0, 0.9, 0.6, 0.4, 0.2, 0.1]


def test_funnels_of_courses_stand_side_by_side(db: Session, courses: Courses) -> None:
    groups = funnel_by(db, TODAY, GroupBy.COURSE)
    assert [group.key for group in groups] == [courses.massaj, courses.smm, None]
    massaj, smm, unknown = (_numbers(group.stages) for group in groups)
    assert massaj == [(6, 6), (5, 5), (3, 3), (1, 1), (0, 0), (0, 0)]
    assert smm == [(3, 3), (3, 2), (3, 1), (3, 3), (2, 2), (1, 1)]
    assert unknown == [(1, 1), (1, 1), (0, 0), (0, 0), (0, 0), (0, 0)]
    # Nobody of the first course studies: 0 of 1 is a real zero, 0 of 0 is nothing.
    assert [stage.step_share for stage in groups[0].stages[-2:]] == [0.0, None]
    assert groups[0].stages[-1].total_share == 0.0


def test_funnel_with_filters(db: Session, courses: Courses) -> None:
    stages = funnel(db, Filters(DAY, DAY, course_ids=(courses.smm, UNKNOWN)))
    assert stages is not None
    assert [stage.count for stage in stages] == [4, 4, 3, 3, 2, 1]
    nobody = funnel(db, Filters(DAY, DAY, course_ids=(999,)))
    assert nobody is not None
    assert _numbers(nobody) == [(0, 0)] * 6
    assert {(stage.step_share, stage.total_share) for stage in nobody} == {(None, None)}


def test_empty_period_has_no_funnel(db: Session, courses: Courses) -> None:
    january = Filters(date(2026, 1, 1), date(2026, 1, 31))
    assert funnel(db, january) is None
    assert funnel_by(db, january, GroupBy.SOURCE) == []


def test_without_a_voucher_list_the_last_stages_are_unknown(db: Session) -> None:
    """Matching has answered "no" for everybody, because there was nobody to compare with."""
    lead = make_lead(db, events_count=1, current_status=LeadStatus.KELADI)
    make_event(db, lead)
    make_match(db, lead)
    make_match(db, make_lead(db))
    stages = funnel(db, TODAY)
    assert stages is not None
    assert _numbers(stages) == [(2, 2), (1, 1), (1, 1), (None, None), (None, None), (None, None)]
    assert [stage.step_share for stage in stages] == [None, 0.5, 1.0, None, None, None]
    assert [stage.total_share for stage in stages] == [1.0, 0.5, 0.5, None, None, None]
    assert _numbers(funnel_by(db, TODAY, GroupBy.COURSE)[0].stages) == _numbers(stages)


def test_without_any_work_the_stages_of_the_operators_are_unknown(db: Session) -> None:
    """Not "nobody was called": the history of the discussion group was never loaded."""
    make_match(db, make_lead(db), make_citizen(db, status_code=VoucherStatus.OQIYAPTI))
    make_match(db, make_lead(db))
    stages = funnel(db, TODAY)
    assert stages is not None
    assert _numbers(stages) == [(2, 2), (None, None), (None, None), (1, 1), (1, 1), (0, 0)]
    assert [stage.step_share for stage in stages] == [None, None, None, None, 1.0, 0.0]
    assert [stage.total_share for stage in stages] == [1.0, None, None, 0.5, 0.5, 0.0]
    assert _numbers(funnel_by(db, TODAY, GroupBy.COURSE)[0].stages) == _numbers(stages)

    make_event(db, make_lead(db, received_at=tashkent("2026-12-01")))
    stages = funnel(db, TODAY)
    assert stages is not None
    assert _numbers(stages)[:3] == [(2, 2), (1, 0), (1, 0)]  # nobody was called, but somebody is studying
