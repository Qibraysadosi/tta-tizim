"""Numbers about the leads of a period, worked out by hand on a week of eight leads."""

from __future__ import annotations

from dataclasses import astuple
from datetime import date, datetime, timedelta
from typing import Any, NamedTuple

import pytest
from sqlalchemy.orm import Session

from app.core.clock import utc_now
from app.models import ApiToken, ImportBatch, Lead
from app.models.enums import (
    ImportKind,
    ImportStatus,
    LeadStatus,
    ParseState,
    SourceCode,
    TokenScope,
)
from app.services.app_settings import AppSettings, LeadSettings
from app.services.leads_state import refresh_leads
from app.services.metrics.filters import UNKNOWN, Filters, GroupBy
from app.services.metrics.leads import (
    Durations,
    LeadCounts,
    Neglected,
    Reach,
    StatusCounts,
    breakdown,
    data_as_of,
    data_reach,
    lead_counts,
    neglected_leads,
    response_times,
)
from tests.factories import make_course, make_district, make_event, make_lead, make_operator, tashkent

SETTINGS = AppSettings()
WEEK = Filters(date(2026, 12, 14), date(2026, 12, 20))  # Monday to Sunday
HOUR = 3600


class Week(NamedTuple):
    massaj: int
    smm: int
    yunusobod: int
    chilonzor: int
    meta: int
    site: int


@pytest.fixture
def week(db: Session) -> Week:
    """Eight leads of five people:

    lead  day  course  district   source  status      events  first answer, seconds (working time)
    a     14   Massaj  Yunusobod  meta    keladi      2       60
    b     14   Massaj  Chilonzor  site    kotarmadi   1       120
    c     15   SMM     Yunusobod  meta    rad_etdi    1       240
    d     15   –       Yunusobod  meta    –           1       600
    e     16   Massaj  –          meta    –           0       –                      again a
    f     16   SMM     Chilonzor  site    keladi      3       54 000 (3 600)         again a
    g     20   Massaj  Yunusobod  meta    oylayapti   1       time unknown           again x
    h     20   Massaj  Yunusobod  meta    raqam_yoq   1       time unknown           again x

    Outside: x came two weeks earlier, y one minute too late, u is a card that nobody could read.
    """
    massaj, smm = make_course(db, "Massaj").id, make_course(db, "SMM").id
    yunusobod, chilonzor = make_district(db, "Yunusobod").id, make_district(db, "Chilonzor").id
    site = SourceCode.SITE

    def at(day: int, clock: str = "10:00") -> datetime:
        return tashkent(date(2026, 12, day), clock)

    x = make_lead(db, received_at=at(1), course_id=massaj, events_count=1, current_status="keladi")
    make_event(db, x)  # the work of the operators is known
    make_lead(db, received_at=at(21, "00:00"), course_id=massaj)
    make_lead(db, received_at=at(16), parse_state=ParseState.UNRECOGNIZED)
    a = make_lead(
        db,
        received_at=at(14, "00:00"),
        course_id=massaj,
        district_id=yunusobod,
        current_status="keladi",
        events_count=2,
        first_response_sec=60,
        first_response_work_sec=60,
    )
    make_lead(  # b
        db,
        received_at=at(14),
        course_id=massaj,
        district_id=chilonzor,
        source=site,
        current_status="kotarmadi",
        events_count=1,
        first_response_sec=120,
        first_response_work_sec=120,
    )
    make_lead(  # c
        db,
        received_at=at(15),
        course_id=smm,
        district_id=yunusobod,
        current_status="rad_etdi",
        events_count=1,
        first_response_sec=240,
        first_response_work_sec=240,
    )
    make_lead(  # d
        db,
        received_at=at(15),
        district_id=yunusobod,
        events_count=1,
        first_response_sec=600,
        first_response_work_sec=600,
    )
    make_lead(db, received_at=at(16), course_id=massaj, duplicate_of_id=a.id)  # e
    f = make_lead(
        db,
        received_at=at(16, "18:00"),
        course_id=smm,
        district_id=chilonzor,
        source=site,
        current_status="keladi",
        events_count=3,
        first_response_sec=15 * HOUR,
        first_response_work_sec=HOUR,
        duplicate_of_id=a.id,
    )
    for status, clock in (("oylayapti", "10:00"), ("raqam_yoq", "23:59")):  # g and h
        make_lead(
            db,
            received_at=at(20, clock),
            course_id=massaj,
            district_id=yunusobod,
            current_status=status,
            events_count=1,
            duplicate_of_id=x.id,
        )
    return Week(massaj, smm, yunusobod, chilonzor, a.source_id, f.source_id)


# ------------------------------------------------------------------------------------------------- counting
def test_counts_of_a_week(db: Session, week: Week) -> None:
    counts = lead_counts(db, WEEK)
    assert counts == LeadCounts(
        leads=8,
        persons=5,  # a (= e = f), b, c, d and x (= g = h)
        processed=7,  # all but e
        statuses=StatusCounts(kotarmadi=1, keladi=2, rad_etdi=1, raqam_yoq=1, oylayapti=1, no_status=2),
    )
    assert counts.processed_share == 0.875  # 7 / 8
    assert counts.statuses is not None
    assert sum(astuple(counts.statuses)) == counts.leads


def test_counts_with_filters(db: Session, week: Week) -> None:
    def leads(**values: Any) -> int:
        counts = lead_counts(db, Filters(WEEK.first, WEEK.last, **values))
        assert counts is not None
        return counts.leads

    assert leads(course_ids=(week.massaj,)) == 5  # a b e g h
    assert leads(course_ids=(UNKNOWN,)) == 1  # d
    assert leads(district_ids=(week.chilonzor, UNKNOWN)) == 3  # b f e
    assert leads(course_ids=(week.massaj,), district_ids=(week.yunusobod,)) == 3  # a g h
    assert leads(course_ids=(week.smm,), source_ids=(week.site,)) == 1  # f


def test_unprocessed_leads_give_a_real_zero(db: Session) -> None:
    make_event(db, make_lead(db, received_at=tashkent("2026-12-01")))  # the operators do work
    for _ in range(5):
        make_lead(db)
    day = date(2026, 12, 22)
    counts = lead_counts(db, Filters(day, day))
    assert counts is not None
    assert (counts.processed, counts.processed_share) == (0, 0.0)
    assert counts.statuses == StatusCounts(no_status=5)


def test_without_any_reaction_or_comment_the_work_is_unknown(db: Session) -> None:
    """Leads come with the channel, marks and comments with the history of its discussion group. Until that
    second file is there, "0 % processed" would accuse the operators of something nobody knows."""
    for _ in range(5):
        make_lead(db, received_at=tashkent("2026-12-14", "10:00"))
    day = Filters(date(2026, 12, 14), date(2026, 12, 14))
    counts = lead_counts(db, day)
    assert counts == LeadCounts(leads=5, persons=5, processed=None, statuses=None)
    assert counts.processed_share is None
    assert [group.counts for group in breakdown(db, day, GroupBy.COURSE)] == [counts]
    assert neglected_leads(db, day, SETTINGS, now=TUESDAY) is None

    make_event(db, make_lead(db, received_at=tashkent("2026-12-15", "10:00")))
    assert lead_counts(db, day) == LeadCounts(5, 5, 0, StatusCounts(no_status=5))
    assert [group.counts.processed for group in breakdown(db, day, GroupBy.COURSE)] == [0]
    neglected = neglected_leads(db, day, SETTINGS, now=TUESDAY)
    assert neglected is not None
    assert neglected.count == 5


def test_an_unfinished_day_is_compared_as_the_other_one_stood_at_that_time(db: Session) -> None:
    """The data end on Tuesday at 12:00. A week ago, until 12:00:
    a  09:00  answered at 09:30, "keladi" at 10:00       counts, processed, keladi
    b  10:00  answered at 11:00, "keladi" only at 17:00  counts, processed, its status then is not known
    c  11:00  answered at 15:00 with "keladi"            counts, not processed yet
    d  12:00  exactly the last moment, not answered      counts
    e  12:01                                             came too late
    """
    keladi, a_week_ago = LeadStatus.KELADI, date(2026, 12, 15)
    for received, answered, marked in (
        ("09:00", "09:30", "10:00"),
        ("10:00", "11:00", "17:00"),
        ("11:00", "15:00", "15:00"),
        ("12:00", None, None),
        ("12:01", None, None),
    ):
        lead = make_lead(db, received_at=tashkent(a_week_ago, received))
        if answered and marked:
            make_event(db, lead, occurred_at=tashkent(a_week_ago, answered))
            make_event(db, lead, keladi, occurred_at=tashkent(a_week_ago, marked))
    refresh_leads(db, SETTINGS)
    today = Filters(date(2026, 12, 22), date(2026, 12, 22))
    before = today.previous(tashkent("2026-12-22", "12:00"))
    assert lead_counts(db, before) == LeadCounts(4, 4, 2, StatusCounts(keladi=1, no_status=3))
    assert lead_counts(db, today.previous()) == LeadCounts(5, 5, 3, StatusCounts(keladi=3, no_status=2))


def test_an_answer_of_unknown_time_counts_as_given(db: Session) -> None:
    """Exports of channels do not tell when a reaction was set; that must not turn it into no answer."""
    lead = make_lead(db, received_at=tashkent("2026-12-15", "09:00"))
    make_event(db, lead, LeadStatus.KELADI, time_estimated=True)
    refresh_leads(db, SETTINGS)
    before = Filters(date(2026, 12, 15), date(2026, 12, 15), until=tashkent("2026-12-15", "12:00"))
    assert lead_counts(db, before) == LeadCounts(1, 1, 1, StatusCounts(keladi=1))


def test_empty_period_is_unknown_but_a_filter_without_leads_is_zero(db: Session, week: Week) -> None:
    make_event(db, make_lead(db, received_at=tashkent("2026-12-01")))
    assert lead_counts(db, Filters(date(2026, 11, 1), date(2026, 11, 30))) is None
    counts = lead_counts(db, Filters(WEEK.first, WEEK.last, course_ids=(999,)))
    assert counts == LeadCounts(0, 0, 0, StatusCounts(0, 0, 0, 0, 0, 0))
    assert counts.processed_share is None  # 0 / 0


def test_previous_week_is_ready_for_comparison(db: Session, week: Week) -> None:
    assert lead_counts(db, WEEK.previous()) is None  # nothing came on 7-13 December
    before = lead_counts(db, Filters(date(2026, 12, 8), date(2026, 12, 14)).previous())  # 1-7 December
    assert before is not None
    assert before.leads == 1  # x


# ------------------------------------------------------------------------------------------------- grouping
@pytest.mark.parametrize(
    ("by", "expected"),
    [
        (GroupBy.COURSE, [("massaj", 5, 3, 4), ("smm", 2, 2, 2), (None, 1, 1, 1)]),
        (GroupBy.DISTRICT, [("yunusobod", 5, 4, 5), ("chilonzor", 2, 2, 2), (None, 1, 1, 0)]),
        (GroupBy.SOURCE, [("meta", 6, 4, 5), ("site", 2, 2, 2)]),
    ],
)
def test_breakdown(
    db: Session, week: Week, by: GroupBy, expected: list[tuple[str | None, int, int, int]]
) -> None:
    """Leads, persons and processed leads. Massaj: a b e g h are a, b and x; everybody but e is processed."""
    rows = [(g.key, g.counts.leads, g.counts.persons, g.counts.processed) for g in breakdown(db, WEEK, by)]
    assert rows == [(name and getattr(week, name), *numbers) for name, *numbers in expected]


def test_breakdown_by_status_and_day(db: Session, week: Week) -> None:
    by_status = [(g.key, g.counts.leads) for g in breakdown(db, WEEK, GroupBy.STATUS)]
    assert by_status == [
        (LeadStatus.KELADI, 2),
        (None, 2),
        (LeadStatus.KOTARMADI, 1),
        (LeadStatus.OYLAYAPTI, 1),
        (LeadStatus.RAD_ETDI, 1),
        (LeadStatus.RAQAM_YOQ, 1),
    ]
    assert all(isinstance(key, LeadStatus) for key, _ in by_status if key is not None)
    by_day = [
        (g.key, g.counts.leads, g.counts.statuses and g.counts.statuses.keladi)
        for g in breakdown(db, WEEK, GroupBy.DAY)
    ]
    assert by_day == [
        (date(2026, 12, 14), 2, 1),
        (date(2026, 12, 15), 2, 0),
        (date(2026, 12, 16), 2, 1),
        (date(2026, 12, 20), 2, 0),
    ]


def test_days_stay_in_their_order_whatever_their_size(db: Session, week: Week) -> None:
    massaj = Filters(WEEK.first, WEEK.last, course_ids=(week.massaj,))
    assert [(g.key, g.counts.leads) for g in breakdown(db, massaj, GroupBy.DAY)] == [
        (date(2026, 12, 14), 2),  # a b
        (date(2026, 12, 16), 1),  # e
        (date(2026, 12, 20), 2),  # g h
    ]


def test_breakdown_respects_the_other_filters(db: Session, week: Week) -> None:
    site = Filters(WEEK.first, WEEK.last, source_ids=(week.site,))
    assert [(g.key, g.counts.leads) for g in breakdown(db, site, GroupBy.COURSE)] == [
        (week.massaj, 1),  # b
        (week.smm, 1),  # f
    ]
    assert breakdown(db, Filters(date(2026, 11, 1), date(2026, 11, 30)), GroupBy.COURSE) == []


# -------------------------------------------------------------------------------------------- answer times
@pytest.mark.parametrize(
    ("seconds", "average", "median", "p90"),
    [
        ([7], 7, 7, 7),
        ([60, 120], 90, 90, 114),  # position 0.9: 60 + 0.9 * 60
        ([600, 60, 240, 120], 255, 180, 492),  # position 0.9 * 3 = 2.7: 240 + 0.7 * 360
        ([30, 30, 30], 30, 30, 30),
        (list(range(11)), 5, 5, 9),  # exactly on the sixth and on the tenth value
    ],
)
def test_summary_of_answer_times(
    db: Session, seconds: list[int], average: float, median: float, p90: float
) -> None:
    for value in seconds:
        make_lead(db, first_response_sec=value, first_response_work_sec=0)
    day = date(2026, 12, 22)
    times = response_times(db, Filters(day, day))
    assert times.leads == len(seconds)
    assert astuple(times.calendar) == pytest.approx((average, median, p90))
    assert times.working == Durations(0, 0, 0)  # answered outside working hours: a real zero


def test_response_times(db: Session, week: Week) -> None:
    times = response_times(db, WEEK)
    assert times.leads == 5  # a b c d f; e was not answered, nobody knows when g and h were
    # 60 + 120 + 240 + 600 + 54 000 = 55 020, / 5 = 11 004; position 0.9 * 4 = 3.6: 600 + 0.6 * 53 400
    assert astuple(times.calendar) == pytest.approx((11_004, 240, 32_640))
    # 60 + 120 + 240 + 600 + 3 600 = 4 620, / 5 = 924; 600 + 0.6 * 3 000
    assert astuple(times.working) == pytest.approx((924, 240, 2_400))


def test_response_times_of_a_few_leads(db: Session, week: Week) -> None:
    massaj = response_times(db, Filters(WEEK.first, WEEK.last, course_ids=(week.massaj,)))
    assert (massaj.leads, massaj.working.median) == (2, 90)  # a 60, b 120
    nobody = response_times(db, Filters(date(2026, 11, 1), date(2026, 11, 30)))
    assert nobody.leads == 0
    assert nobody.calendar == nobody.working == Durations(None, None, None)


# ----------------------------------------------------------------------------------------- the last moment
def test_as_of_is_the_latest_moment_in_the_database(db: Session) -> None:
    now = tashkent("2026-12-22", "15:00")
    assert data_as_of(db, now) is None
    lead = make_lead(db, received_at=tashkent("2026-12-19", "12:00"))
    assert data_as_of(db, now) == tashkent("2026-12-19", "12:00")
    make_event(db, lead, occurred_at=tashkent("2026-12-20", "00:10"))  # another day in Tashkent, not in UTC
    make_event(db, lead, occurred_at=tashkent("2026-12-19", "23:50"))
    assert data_as_of(db, now) == tashkent("2026-12-20", "00:10")
    make_lead(db, received_at=tashkent("2026-12-21", "09:00"), parse_state=ParseState.UNRECOGNIZED)
    assert data_as_of(db, now) == tashkent("2026-12-21", "09:00")


def test_as_of_is_never_later_than_now(db: Session) -> None:
    make_lead(db, received_at=tashkent("2100-01-01"))  # a wrong clock somewhere
    assert data_as_of(db, tashkent("2026-12-22")) == tashkent("2026-12-22")
    before = utc_now()
    as_of = data_as_of(db)
    assert as_of is not None
    assert before <= as_of <= utc_now()


# ------------------------------------------------------------------------------------------ neglected leads
SINCE_FRIDAY = Filters(date(2026, 12, 18), date(2026, 12, 21))
TUESDAY = tashkent("2026-12-22", "15:00")


@pytest.fixture
def weekend(db: Session) -> dict[int, str]:
    """The export was made on Monday at 10:30. Three working hours before that is Saturday 16:30:
    1.5 hours on Monday and the last 1.5 hours of Saturday; Sunday is a day off."""
    names = {}
    for name, day, clock in (
        ("friday", 18, "17:00"),
        ("answered", 18, "17:00"),
        ("on the limit", 19, "16:30"),
        ("a minute later", 19, "16:31"),
        ("sunday", 20, "12:00"),
        ("seen by the owner only", 18, "09:00"),
    ):
        names[make_lead(db, received_at=tashkent(date(2026, 12, day), clock)).id] = name
    leads = {name: db.get_one(Lead, lead_id) for lead_id, name in names.items()}
    make_event(db, leads["answered"], occurred_at=tashkent("2026-12-21", "10:30"))
    owner = make_operator(db, "Rahbar", counts_in_reports=False)
    make_event(db, leads["seen by the owner only"], LeadStatus.KELADI, operator=owner)
    refresh_leads(db, SETTINGS)
    return names


def test_neglected_leads_are_measured_at_the_last_known_moment(db: Session, weekend: dict[int, str]) -> None:
    neglected = neglected_leads(db, SINCE_FRIDAY, SETTINGS, now=TUESDAY)
    assert neglected is not None
    assert neglected.as_of == tashkent("2026-12-21", "10:30")
    assert neglected.count == 3
    assert [(weekend[lead.lead_id], lead.waiting_sec) for lead in neglected.leads] == [
        ("on the limit", 3 * HOUR),
        ("friday", int(11.5 * HOUR)),  # Friday 1, Saturday 9, Monday 1.5
        ("seen by the owner only", int(19.5 * HOUR)),  # Friday 9, Saturday 9, Monday 1.5
    ]
    assert neglected.leads[1].received_at == tashkent("2026-12-18", "17:00")


def test_neglect_limit_and_schedule_come_from_the_settings(db: Session, weekend: dict[int, str]) -> None:
    patient = SETTINGS.model_copy(update={"leads": LeadSettings(neglect_hours=12)})
    neglected = neglected_leads(db, SINCE_FRIDAY, patient, now=TUESDAY)
    assert neglected is not None
    assert [weekend[lead.lead_id] for lead in neglected.leads] == ["seen by the owner only"]


def test_moments_of_the_future_do_not_shift_the_limit(db: Session, weekend: dict[int, str]) -> None:
    """At 10:00 the limit is Saturday 16:00, whatever a wrong clock has written into the database."""
    now = tashkent("2026-12-21", "10:00")
    neglected = neglected_leads(db, SINCE_FRIDAY, SETTINGS, now=now)
    assert neglected is not None
    assert (neglected.as_of, neglected.count) == (now, 2)


def test_neglected_leads_come_in_pages(db: Session, weekend: dict[int, str]) -> None:
    page = neglected_leads(db, SINCE_FRIDAY, SETTINGS, now=TUESDAY, limit=1, offset=1)
    assert page is not None
    assert page.count == 3
    assert [weekend[lead.lead_id] for lead in page.leads] == ["friday"]


def test_neglected_leads_follow_the_filters(db: Session, weekend: dict[int, str]) -> None:
    saturday = Filters(date(2026, 12, 19), date(2026, 12, 21))
    neglected = neglected_leads(db, saturday, SETTINGS, now=TUESDAY)
    assert neglected is not None
    assert neglected.count == 1
    nobody = neglected_leads(db, Filters(SINCE_FRIDAY.first, TUESDAY.date(), (999,)), SETTINGS, now=TUESDAY)
    assert nobody is not None
    assert (nobody.count, nobody.leads) == (0, ())


def test_neglected_leads_of_an_empty_period_are_unknown(db: Session, weekend: dict[int, str]) -> None:
    january = Filters(date(2026, 1, 1), date(2026, 1, 31))
    assert neglected_leads(db, january, SETTINGS, now=TUESDAY) is None


# ---------------------------------------------------------------------------- how far the answers are loaded
CHANNEL, GROUP = "private_channel", "private_supergroup"
MONDAY_EVENING = tashkent("2026-12-21", "18:00")


def _export(db: Session, *chats: tuple[str, datetime], status: ImportStatus = ImportStatus.DONE) -> None:
    """An import of these chats: the type and the last moment of each, as the importer notes them."""
    summary = {"chats": [{"id": kind, "type": kind, "last_at": end.isoformat()} for kind, end in chats]}
    values = {"file_name": "result.json", "sha256": "0", "summary": summary}
    db.add(ImportBatch(kind=ImportKind.TELEGRAM, status=status, **values))
    db.flush()


def _token(db: Session, scope: TokenScope, last_used_at: datetime | None) -> None:
    values = {"name": scope, "prefix": "tta", "token_hash": scope, "scopes": [scope]}
    db.add(ApiToken(last_used_at=last_used_at, **values))
    db.flush()


@pytest.fixture
def renewed(db: Session) -> datetime:
    """The newest lead came on Tuesday at 14:00, the newest answer was given on Monday at 10:30."""
    newest = tashkent("2026-12-22", "14:00")
    lead = make_lead(db, received_at=tashkent("2026-12-21", "10:00"))
    make_event(db, lead, occurred_at=tashkent("2026-12-21", "10:30"))
    make_lead(db, received_at=newest)
    return newest


def _work_until(db: Session) -> datetime | None:
    reach = data_reach(db, TUESDAY)
    assert reach is not None
    assert reach.as_of == tashkent("2026-12-22", "14:00")
    return reach.work_until


def test_answers_reach_as_far_as_the_history_of_the_group(db: Session, renewed: datetime) -> None:
    assert _work_until(db) == renewed  # nothing is known about files: everything came together
    _export(db, (CHANNEL, renewed))
    assert _work_until(db) == renewed  # reactions may stand in the channel itself
    _export(db, (GROUP, tashkent("2026-12-20", "12:00")), (CHANNEL, tashkent("2026-12-20", "13:00")))
    assert _work_until(db) == tashkent("2026-12-21", "10:30")  # an answer that is known came later
    _export(db, (GROUP, MONDAY_EVENING))
    _export(db, (GROUP, tashkent("2026-12-21", "12:00")))  # an older export, uploaded later
    _export(db, (GROUP, renewed), status=ImportStatus.FAILED)
    assert _work_until(db) == MONDAY_EVENING
    _export(db, (GROUP, renewed - timedelta(minutes=61)))
    assert _work_until(db) == renewed - timedelta(minutes=61)
    _export(db, (GROUP, renewed - timedelta(minutes=60)))  # the channel was exported right after the group
    assert _work_until(db) == renewed
    _export(db, (GROUP, renewed + timedelta(minutes=30)))
    assert _work_until(db) == renewed  # never later than the data


def test_answers_that_a_bot_sends_reach_up_to_its_last_call(db: Session, renewed: datetime) -> None:
    """The group was exported once, in the beginning. Since then silence means that nobody has answered."""
    _export(db, (GROUP, tashkent("2026-12-20", "12:00")))
    _token(db, TokenScope.INGEST_LEADS, renewed)  # knows nothing about answers
    assert _work_until(db) == tashkent("2026-12-21", "10:30")
    _token(db, TokenScope.INGEST_EVENTS, MONDAY_EVENING)
    assert _work_until(db) == MONDAY_EVENING


def test_reactions_in_the_channel_say_nothing_about_the_group(db: Session, renewed: datetime) -> None:
    """The new export of the channel shows a thumb under its newest post. Its time is a guess: that of the
    post. Whether somebody has answered the other new leads in the group is as unknown as before.
    """
    _export(db, (GROUP, MONDAY_EVENING))
    _export(db, (CHANNEL, renewed))
    lead = make_lead(db, received_at=renewed, events_count=1, current_status=LeadStatus.KELADI)
    make_event(db, lead, LeadStatus.KELADI, occurred_at=renewed, time_estimated=True)
    assert _work_until(db) == MONDAY_EVENING
    counts = lead_counts(db, Filters(date(2026, 12, 22), date(2026, 12, 22)))
    assert counts is not None
    assert (counts.leads, counts.processed, counts.statuses) == (2, None, None)


def test_answers_of_a_bot_without_any_export_of_the_group(db: Session, renewed: datetime) -> None:
    _export(db, (CHANNEL, renewed))
    _token(db, TokenScope.INGEST_EVENTS, MONDAY_EVENING)
    assert _work_until(db) == MONDAY_EVENING


def test_the_part_of_a_period_whose_answers_are_loaded() -> None:
    monday, tuesday, sunday = date(2026, 12, 21), date(2026, 12, 22), date(2026, 12, 20)
    reach = Reach(tashkent("2026-12-22", "14:00"), MONDAY_EVENING)
    assert reach.answered(Filters(sunday, tuesday)) == Filters(sunday, tuesday, until=MONDAY_EVENING)
    assert reach.answered(Filters(sunday, monday)) == Filters(sunday, monday, until=MONDAY_EVENING)
    assert reach.answered(Filters(sunday, sunday)) == Filters(sunday, sunday)  # was over by then
    assert reach.answered(Filters(tuesday, tuesday)) is None
    # Files that end together, the usual case, are not cut: the count is the one of the other tiles.
    assert Reach(MONDAY_EVENING, MONDAY_EVENING).answered(Filters(monday, monday)) == Filters(monday, monday)
    assert Reach(MONDAY_EVENING, None).answered(Filters(monday, monday)) is None


def test_leads_after_the_last_known_answer_are_counted_apart(db: Session, weekend: dict[int, str]) -> None:
    """The group ends on Monday at 10:30, like `weekend`. Then the channel alone is renewed until Tuesday."""
    _export(db, (GROUP, tashkent("2026-12-21", "10:30")))
    for clock in ("09:00", "12:00", "12:01"):  # three working hours before 15:00 is 12:00
        weekend[make_lead(db, received_at=tashkent("2026-12-22", clock)).id] = clock
    make_lead(db, received_at=TUESDAY)
    until_today = Filters(SINCE_FRIDAY.first, TUESDAY.date())
    neglected = neglected_leads(db, until_today, SETTINGS, now=TUESDAY)
    assert neglected is not None
    assert (neglected.as_of, neglected.count) == (tashkent("2026-12-21", "10:30"), 3)  # as before
    names = [weekend[lead.lead_id] for lead in neglected.leads]
    assert names == ["on the limit", "friday", "seen by the owner only"]
    assert neglected.unknown == 4  # "a minute later" and "sunday", then 09:00 and 12:00
    # Of a day that nobody can judge there is no number at all; before the first limit is reached it is 0.
    monday, tuesday = Filters(date(2026, 12, 21), TUESDAY.date()), Filters(TUESDAY.date(), TUESDAY.date())
    for period in (monday, tuesday):
        found = neglected_leads(db, period, SETTINGS, now=TUESDAY)
        assert found == Neglected(tashkent("2026-12-21", "10:30"), None, (), 2)
    found = neglected_leads(db, tuesday, SETTINGS, now=tashkent("2026-12-22", "11:59"))
    assert found is not None
    assert (found.count, found.unknown) == (0, 0)


def test_neglected_leads_of_an_empty_database_are_unknown(db: Session) -> None:
    assert neglected_leads(db, WEEK, SETTINGS, now=TUESDAY + timedelta(days=1)) is None
