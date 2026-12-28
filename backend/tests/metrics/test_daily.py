"""The day-by-day series and the table `kpi_daily` behind them.

First a tiny example by hand, then a random world of 400 leads: there the precomputed numbers, the numbers
counted from the leads and a plain Python count over all rows must be the same.
"""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import astuple, dataclass, replace
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.core.clock import local_day
from app.models import KpiDaily, Lead, LeadEvent, Match, VoucherCitizen
from app.models.enums import EventKind, KpiDimension, LeadStatus, ParseState, SourceCode, VoucherStatus
from app.services.app_settings import AppSettings
from app.services.leads_state import EventFacts, derive, refresh_leads
from app.services.metrics.daily import DailyPoint, daily_series, rebuild_daily
from app.services.metrics.filters import UNKNOWN, Filters
from app.services.metrics.leads import StatusCounts, lead_counts
from app.services.metrics.operators import WorkDay, operator_days, operator_table
from tests.factories import (
    make_citizen,
    make_course,
    make_district,
    make_event,
    make_lead,
    make_match,
    make_operator,
    make_source,
    tashkent,
)

SETTINGS = AppSettings()
MONDAY, TUESDAY, WEDNESDAY = (date(2026, 12, day) for day in (14, 15, 16))


# -------------------------------------------------------------------------------------------------- by hand
@dataclass(frozen=True, slots=True)
class Example:
    first: Lead
    second: Lead
    third: Lead
    massaj: int
    source: int
    aziza: int


@pytest.fixture
def example(db: Session) -> Example:
    """Monday: the first lead (keladi, studying) and an unreadable card. Tuesday: a repeated application of
    the same person for an unknown course (ko'tarmadi) and a lead nobody has touched, one minute before
    midnight. Aziza handled the first lead on both days, the second one on Tuesday."""
    aziza, massaj = make_operator(db, "Aziza"), make_course(db, "Massaj").id
    first = make_lead(db, received_at=tashkent(MONDAY, "00:00"), course_id=massaj)
    second = make_lead(db, received_at=tashkent(TUESDAY), duplicate_of_id=first.id)
    third = make_lead(db, received_at=tashkent(TUESDAY, "23:59"), course_id=massaj)
    make_lead(db, received_at=tashkent(MONDAY), parse_state=ParseState.UNRECOGNIZED)
    make_event(db, first, LeadStatus.KOTARMADI, operator=aziza, occurred_at=tashkent(MONDAY, "12:00"))
    make_event(db, first, LeadStatus.KELADI, operator=aziza, occurred_at=tashkent(TUESDAY, "12:00"))
    make_event(db, second, LeadStatus.KOTARMADI, operator=aziza, occurred_at=tashkent(TUESDAY, "13:00"))
    make_match(db, first, make_citizen(db, status_code=VoucherStatus.OQIYAPTI))
    refresh_leads(db, SETTINGS)
    return Example(first, second, third, massaj, first.source_id, aziza.id)


def _stored(db: Session) -> dict[tuple[date, KpiDimension, int], tuple[int, ...]]:
    """Leads, first applications, processed; six statuses; in the voucher system, studying, finished."""
    return {(row[0], row[1], row[2]): tuple(row[3:]) for row in db.execute(select(KpiDaily.__table__))}


def test_rows_of_two_days(db: Session, example: Example) -> None:
    assert rebuild_daily(db, SETTINGS) == 11
    monday = (1, 1, 1, 0, 1, 0, 0, 0, 0, 1, 1, 0)  # the first lead: its status now is "keladi"
    tuesday = (2, 1, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0)  # the second and the third
    assert _stored(db) == {
        (MONDAY, KpiDimension.ALL, 0): monday,
        (MONDAY, KpiDimension.COURSE, example.massaj): monday,
        (MONDAY, KpiDimension.DISTRICT, 0): monday,
        (MONDAY, KpiDimension.SOURCE, example.source): monday,
        (TUESDAY, KpiDimension.ALL, 0): tuesday,
        (TUESDAY, KpiDimension.COURSE, 0): (1, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0),
        (TUESDAY, KpiDimension.COURSE, example.massaj): (1, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0),
        (TUESDAY, KpiDimension.DISTRICT, 0): tuesday,
        (TUESDAY, KpiDimension.SOURCE, example.source): tuesday,
        # Aziza by the day of the work: "ko'tarmadi" on Monday, "keladi" and "ko'tarmadi" on Tuesday
        (MONDAY, KpiDimension.OPERATOR, example.aziza): (1, 1, 1, 1, 0, 0, 0, 0, 0, 1, 1, 0),
        (TUESDAY, KpiDimension.OPERATOR, example.aziza): (2, 1, 2, 1, 1, 0, 0, 0, 0, 1, 1, 0),
    }


def test_series_has_every_day_of_the_period(db: Session, example: Example) -> None:
    rebuild_daily(db, SETTINGS)
    points = daily_series(db, Filters(MONDAY, WEDNESDAY))
    assert points == [
        DailyPoint(MONDAY, 1, 1, 1, StatusCounts(keladi=1), 1, 1, 0),
        DailyPoint(TUESDAY, 2, 1, 1, StatusCounts(kotarmadi=1, no_status=1), 0, 0, 0),
        DailyPoint(WEDNESDAY, 0, 0, 0, StatusCounts(), 0, 0, 0),
    ]
    assert [point.processed_share for point in points] == [1.0, 0.5, None]
    assert daily_series(db, Filters(date(2026, 1, 1), date(2026, 1, 31))) == []


def test_operator_filter_keeps_the_day_of_arrival(db: Session, example: Example) -> None:
    rebuild_daily(db, SETTINGS)
    aziza = Filters(MONDAY, TUESDAY, operator_ids=(example.aziza,))
    assert [point.leads for point in daily_series(db, aziza)] == [1, 1]  # the first and the second lead
    assert [day.handled for day in operator_days(db, aziza, SETTINGS)] == [1, 2]


def test_voucher_numbers_are_unknown_without_a_voucher_list(db: Session) -> None:
    make_lead(db, received_at=tashkent(MONDAY))
    rebuild_daily(db, SETTINGS)
    for filters in (Filters(MONDAY, TUESDAY), Filters(MONDAY, TUESDAY, course_ids=(1, UNKNOWN))):
        points = daily_series(db, filters)
        assert [(point.leads, point.in_voucher, point.studying, point.finished) for point in points] == [
            (1, None, None, None),
            (0, None, None, None),
        ]


def test_the_work_is_unknown_without_any_reaction_or_comment(db: Session) -> None:
    lead = make_lead(db, received_at=tashkent(MONDAY))
    make_citizen(db)
    rebuild_daily(db, SETTINGS)
    for filters in (Filters(MONDAY, TUESDAY), Filters(MONDAY, TUESDAY, course_ids=(1, UNKNOWN))):
        assert daily_series(db, filters) == [
            DailyPoint(MONDAY, 1, 1, None, None, 0, 0, 0),
            DailyPoint(TUESDAY, 0, 0, None, None, 0, 0, 0),
        ]
    make_event(db, lead, occurred_at=tashkent(WEDNESDAY))
    refresh_leads(db, SETTINGS)
    rebuild_daily(db, SETTINGS)
    assert daily_series(db, Filters(TUESDAY, TUESDAY)) == []  # nothing arrived
    monday, tuesday = daily_series(db, Filters(MONDAY, TUESDAY))
    assert (monday.processed, tuesday.processed, tuesday.statuses) == (1, 0, StatusCounts())


def test_stored_days_are_whole_days(db: Session, example: Example) -> None:
    """A comparison with half a day has to be counted, whatever `kpi_daily` holds."""
    rebuild_daily(db, SETTINGS)
    noon = Filters(TUESDAY, TUESDAY, until=tashkent(TUESDAY, "12:30"))
    assert [point.leads for point in daily_series(db, noon)] == [1]  # the third lead came at 23:59
    aziza = Filters(TUESDAY, TUESDAY, operator_ids=(example.aziza,), until=noon.until)
    assert [day.handled for day in operator_days(db, aziza, SETTINGS)] == [1]  # the other one was at 13:00


def test_only_the_given_days_are_counted_anew(db: Session, example: Example) -> None:
    rebuild_daily(db, SETTINGS)
    before = _stored(db)
    example.first.current_status = LeadStatus.RAD_ETDI
    example.second.current_status = LeadStatus.RAD_ETDI
    db.flush()

    assert rebuild_daily(db, SETTINGS, set()) == 0  # no days, not "all days"
    assert _stored(db) == before
    assert rebuild_daily(db, SETTINGS, {TUESDAY, WEDNESDAY}) == 6
    after = _stored(db)
    assert after[MONDAY, KpiDimension.ALL, 0] == before[MONDAY, KpiDimension.ALL, 0]
    assert after[TUESDAY, KpiDimension.ALL, 0] == (2, 1, 1, 0, 0, 1, 0, 0, 1, 0, 0, 0)


def test_days_that_became_empty_disappear(db: Session, example: Example) -> None:
    rebuild_daily(db, SETTINGS)
    db.delete(example.second)
    db.delete(example.third)
    db.flush()
    assert rebuild_daily(db, SETTINGS) == 6
    # Nobody arrives on Tuesday any more, but the second call to the first lead was made on that day.
    assert [key[1:] for key in _stored(db) if key[0] == TUESDAY] == [(KpiDimension.OPERATOR, example.aziza)]


# --------------------------------------------------------------------------------------------- a random world
PERIOD = Filters(date(2026, 12, 1), date(2026, 12, 12))


@dataclass(frozen=True, slots=True)
class World:
    courses: list[int]
    districts: list[int]
    sources: list[int]
    operators: list[int]  # with UNKNOWN and one who is not counted in reports
    leads: list[Lead]
    events: dict[int, list[LeadEvent]]  # by lead, in the order of time, only those that count
    citizens: dict[int, VoucherCitizen]  # by lead, only those in the latest list


@pytest.fixture
def world(db: Session) -> World:
    rng = random.Random(2026)
    courses = [make_course(db, name).id for name in ("Massaj", "SMM", "Vizaj")]
    districts = [make_district(db, name).id for name in ("Yunusobod", "Chilonzor", "Qibray")]
    sources = [make_source(db, code).id for code in (SourceCode.META_FORM, SourceCode.SITE, SourceCode.OTHER)]
    operators = [make_operator(db, name).id for name in ("Aziza", "Malika", "Nodira")]
    owner = make_operator(db, "Rahbar", counts_in_reports=False).id

    def moment(start: datetime, days: int) -> datetime:
        return start + timedelta(seconds=rng.randrange(days * 24 * 3600))

    start = tashkent(PERIOD.first, "00:00")
    leads = [
        {
            "external_id": f"lead:{number}",
            "source_id": rng.choice(sources),
            "received_at": (at := moment(start, PERIOD.days)),
            "received_day": local_day(at),
            "course_id": rng.choice([*courses, None]),
            "district_id": rng.choice([*districts, None]),
            "parse_state": rng.choices(list(ParseState), (75, 15, 10))[0],
        }
        for number in range(400)
    ]
    db.execute(insert(Lead), leads)
    stored = list(db.scalars(select(Lead).order_by(Lead.id)))
    for earlier, lead in zip(stored, stored[7:], strict=False):
        if rng.random() < 0.2 and earlier.duplicate_of_id is None:
            lead.duplicate_of_id = earlier.id
    events, matches = [], []
    for lead in stored:
        for number in range(rng.choice((0, 1, 1, 2, 3, 4))):
            is_comment = rng.random() < 0.3
            at = moment(lead.received_at, 3)
            events.append(
                {
                    "external_id": f"event:{lead.id}:{number}",
                    "lead_id": lead.id,
                    "kind": EventKind.COMMENT if is_comment else EventKind.REACTION,
                    "status_code": None if is_comment or rng.random() < 0.1 else rng.choice(list(LeadStatus)),
                    "occurred_at": at,
                    "occurred_day": local_day(at),
                    "time_estimated": rng.random() < 0.15,
                    "removed_at": None if is_comment or rng.random() < 0.85 else at + timedelta(hours=5),
                    "operator_id": rng.choice([*operators, *operators, owner, None]),
                }
            )
        if rng.random() < 0.5:
            citizen = make_citizen(
                db, status_code=rng.choice(list(VoucherStatus)), is_active=rng.random() < 0.8
            )
            matches.append(make_match(db, lead, citizen))
    db.execute(insert(LeadEvent), events)
    refresh_leads(db, SETTINGS)
    rebuild_daily(db, SETTINGS)
    db.expire_all()

    counted: defaultdict[int, list[LeadEvent]] = defaultdict(list)
    for event in db.scalars(select(LeadEvent).order_by(LeadEvent.occurred_at, LeadEvent.id)):
        if event.operator_id != owner:
            counted[event.lead_id].append(event)
    citizens = {
        match.lead_id: match.citizen
        for match in db.scalars(select(Match))
        if match.lead_id and match.citizen and match.citizen.is_active
    }
    return World(courses, districts, sources, [UNKNOWN, *operators, owner], stored, counted, citizens)


def _fits(lead: Lead, filters: Filters) -> bool:
    chosen = (
        (lead.course_id, filters.course_ids),
        (lead.district_id, filters.district_ids),
        (lead.source_id, filters.source_ids),
    )
    is_chosen = all(not ids or (value or UNKNOWN) in ids for value, ids in chosen)
    return is_chosen and lead.parse_state != ParseState.UNRECOGNIZED


def _events(world: World, lead: Lead, filters: Filters) -> list[LeadEvent]:
    ids = filters.operator_ids
    return [event for event in world.events[lead.id] if not ids or (event.operator_id or UNKNOWN) in ids]


def _statuses(statuses: Iterable[LeadStatus | None]) -> StatusCounts:
    numbers = dict.fromkeys([*LeadStatus, "no_status"], 0)
    for status in statuses:
        numbers[status or "no_status"] += 1
    return StatusCounts(*numbers.values())


def _plain_series(world: World, filters: Filters) -> list[DailyPoint]:
    points = []
    for day in filters.each_day():
        leads = [lead for lead in world.leads if lead.received_day == day and _fits(lead, filters)]
        if filters.operator_ids:
            leads = [lead for lead in leads if _events(world, lead, filters)]
        codes = [world.citizens[lead.id].status_code for lead in leads if lead.id in world.citizens]
        points.append(
            DailyPoint(
                day=day,
                leads=len(leads),
                first_time=sum(lead.duplicate_of_id is None for lead in leads),
                processed=sum(bool(world.events[lead.id]) for lead in leads),
                statuses=_statuses(lead.current_status for lead in leads),
                in_voucher=len(codes),
                studying=codes.count(VoucherStatus.OQIYAPTI),
                finished=codes.count(VoucherStatus.TUGATGAN),
            )
        )
    return points


def _plain_work(world: World, filters: Filters) -> tuple[int, StatusCounts, int]:
    """Handled leads, how the work on them ended, comments. The status rule is that of `leads_state`."""
    ends, comments = [], 0
    for lead in world.leads:
        events = [e for e in _events(world, lead, filters) if filters.first <= e.occurred_day <= filters.last]
        if not events or not _fits(lead, filters):
            continue
        facts = [
            EventFacts(
                e.kind,
                e.occurred_at,
                e.time_estimated,
                e.status_code,
                e.operator_id,
                e.removed_at is not None,
            )
            for e in events
        ]
        result = derive(lead.received_at, facts, SETTINGS.status_map.priority, SETTINGS.work)
        ends.append(result["current_status"])
        comments += result["comments_count"]
    return len(ends), _statuses(ends), comments


def _counted(world: World, filters: Filters) -> Filters:
    """The same leads, but with a filter that `kpi_daily` has no rows for: all sources or all courses."""
    if filters.source_ids:
        return replace(filters, course_ids=(UNKNOWN, *world.courses))
    return replace(filters, source_ids=tuple(world.sources))


def _single_filters(world: World) -> list[Filters]:
    return [
        PERIOD,
        *(replace(PERIOD, course_ids=(i,)) for i in (UNKNOWN, *world.courses)),
        *(replace(PERIOD, district_ids=(i,)) for i in (UNKNOWN, *world.districts)),
        *(replace(PERIOD, source_ids=(i,)) for i in world.sources),
    ]


def test_precomputed_series_equal_counted_ones(db: Session, world: World) -> None:
    for filters in _single_filters(world):
        plain = _plain_series(world, filters)
        assert daily_series(db, filters) == plain
        assert daily_series(db, _counted(world, filters)) == plain
        busy = (point for point in plain if point.leads and point.in_voucher and point.statuses)
        assert any(point.statuses and point.statuses.keladi for point in busy)


def test_series_with_several_filters(db: Session, world: World) -> None:
    aziza, malika, owner = world.operators[1], world.operators[2], world.operators[-1]
    massaj, smm, _ = world.courses
    for values in (
        {"course_ids": (massaj, UNKNOWN)},
        {"course_ids": (massaj, smm), "district_ids": (world.districts[0], UNKNOWN)},
        {"operator_ids": (aziza,)},
        {"operator_ids": (UNKNOWN, malika), "source_ids": (world.sources[0],)},
        {"operator_ids": (owner,)},
    ):
        filters = replace(PERIOD, **values)
        assert daily_series(db, filters) == _plain_series(world, filters)


def test_days_add_up_to_the_period(db: Session, world: World) -> None:
    for filters in _single_filters(world):
        points, counts = daily_series(db, filters), lead_counts(db, filters)
        assert counts is not None
        assert counts.statuses is not None
        assert sum(point.leads for point in points) == counts.leads
        assert sum(point.processed or 0 for point in points) == counts.processed
        columns = zip(*(astuple(point.statuses) for point in points if point.statuses), strict=True)
        assert tuple(map(sum, columns)) == astuple(counts.statuses)


def test_precomputed_days_of_operators_equal_counted_ones(db: Session, world: World) -> None:
    whole = replace(PERIOD, last=PERIOD.last + timedelta(days=3))  # the last leads are called later
    for operator_ids in ((), *((i,) for i in world.operators)):
        filters = replace(whole, operator_ids=operator_ids)
        plain = []
        for day in filters.each_day():
            handled, statuses, _ = _plain_work(world, replace(filters, first=day, last=day))
            plain.append(WorkDay(day, handled, statuses))
        assert operator_days(db, filters, SETTINGS) == plain
        assert operator_days(db, _counted(world, filters), SETTINGS) == plain
        assert any(day.handled for day in plain) == (operator_ids != (world.operators[-1],))


def test_operator_table_equals_a_plain_count(db: Session, world: World) -> None:
    middle = replace(PERIOD, first=date(2026, 12, 4), last=date(2026, 12, 7))
    for filters in (middle, replace(middle, course_ids=(world.courses[0], UNKNOWN)), PERIOD):
        table = operator_table(db, filters, SETTINGS)
        assert table.total is not None
        numbers = {
            row.operator_id or UNKNOWN: (row.work.handled, row.work.statuses, row.work.comments)
            for row in table.rows
        }
        assert numbers == {
            i: _plain_work(world, replace(filters, operator_ids=(i,))) for i in world.operators[:-1]
        }
        total = table.total
        assert (total.handled, total.statuses, total.comments) == _plain_work(world, filters)


def test_single_filters_are_read_from_the_table(db: Session, world: World) -> None:
    """With the table emptied only the series that use it change: so the comparisons above do compare."""
    db.execute(delete(KpiDaily))
    for filters in _single_filters(world):
        assert not any(point.leads for point in daily_series(db, filters))
        assert any(point.leads for point in daily_series(db, _counted(world, filters)))
    aziza = replace(PERIOD, operator_ids=(world.operators[1],))
    assert not any(day.handled for day in operator_days(db, aziza, SETTINGS))
    assert any(day.handled for day in operator_days(db, _counted(world, aziza), SETTINGS))
