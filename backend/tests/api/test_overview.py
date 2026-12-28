"""The home page: tiles, the chart, alerts, and what an operator gets instead."""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ImportBatch, Lead, VoucherGroup
from app.models.enums import ImportKind, ImportStatus, LeadStatus, ParseState, Role
from app.services.app_settings import save_section
from app.services.backups import MARK
from tests.api.conftest import OpenPanel, Panel
from tests.api.world import AS_OF, World, refresh
from tests.factories import (
    make_ad,
    make_attendance,
    make_citizen,
    make_course,
    make_event,
    make_group,
    make_lead,
    tashkent,
)

NOTHING = {"value": None, "previous": None, "previous_until": None, "change": None}
# The data end on the 22nd at 14:00 (09:00 UTC). So long count the day before, last week, the 30 days before.
YESTERDAY, LAST_WEEK, BEFORE = "2026-12-21T09:00:00Z", "2026-12-15T09:00:00Z", "2026-11-22T09:00:00Z"
MISSING = [
    {
        "code": "import_missing",
        "severity": "info",
        "count": None,
        "params": {"source": kind},
        "target": "import",
    }
    for kind in ("telegram", "sheet", "voucher", "attendance", "ads")
]


def _alerts(panel: Panel, **params: Any) -> list[tuple[str, str, int | None, dict[str, Any], str | None]]:
    """Without the notes about sources that were never imported."""
    return [
        (alert["code"], alert["severity"], alert["count"], alert["params"], alert["target"])
        for alert in panel.get("/overview", **params)["alerts"]
        if alert["code"] != "import_missing"
    ]


# ------------------------------------------------------------------------------------------------- tiles
def test_tiles(rahbar: Panel, world: World) -> None:
    overview = rahbar.get("/overview")
    assert overview["period"] == {"first_day": "2026-11-23", "last_day": "2026-12-22"}
    assert overview["previous_period"] == {"first_day": "2026-10-24", "last_day": "2026-11-22"}
    assert overview["as_of"] == AS_OF
    assert overview["tiles"] == {
        # jasur, nodira, bek; yesterday until 14:00 only again, malika came at 17:30
        "today_leads": {"value": 3, "previous": 1, "previous_until": YESTERDAY, "change": 2.0},
        # again; dilnoza, vali
        "week_keladi": {"value": 1, "previous": 2, "previous_until": LAST_WEEK, "change": -0.5},
        "leads": {"value": 7, "previous": 1, "previous_until": BEFORE, "change": 6.0, "persons": 6},
        "processed_share": {
            "value": 4 / 7,
            "previous": 1.0,
            "previous_until": BEFORE,
            "change": pytest.approx(-3 / 7),
        },
        "neglected": {"count": 2, "hours": 3.0, "as_of": AS_OF, "unknown": 0},  # malika, jasur
        "voucher_coverage": {
            "value": 4 / 7,
            "previous": 1.0,
            "previous_until": BEFORE,
            "change": pytest.approx(-3 / 7),
            "leads": 7,
            "found": 4,
            "to_check": 1,
            "several": 0,
        },
        "not_admitted": None,  # no attendance yet
        "cost_per_lead": {"costs": [], "reason": "no_data", "first_day": None, "last_day": None, "gaps": []},
    }
    assert overview["statuses"] == {
        "keladi": 3,
        "oylayapti": 0,
        "kotarmadi": 0,
        "rad_etdi": 1,
        "raqam_yoq": 0,
        "none": 3,
    }
    assert overview["work"] is None


def test_week_begins_on_monday(db: Session, rahbar: Panel) -> None:
    for day in ("2026-12-13", "2026-12-14", "2026-12-20", "2026-12-21"):  # two Sundays, two Mondays
        make_event(db, make_lead(db, received_at=tashkent(day, "10:00")), LeadStatus.KELADI)  # at 10:30
    refresh(db)
    assert rahbar.get("/overview")["tiles"]["week_keladi"] == {
        "value": 1,
        "previous": 1,
        "previous_until": "2026-12-14T05:30:00Z",
        "change": 0.0,
    }


def test_half_a_day_is_compared_with_half_a_day(db: Session, rahbar: Panel) -> None:
    """The data end today at 11:00. A week ago 4 leads came until then and 6 later, all of them were answered
    in the end; today it is 3 leads. "70 % less, 50 points fewer answered" would be news without any truth.
    """
    a_week_ago, answered = "2026-12-15", LeadStatus.KELADI
    for clock, after in (("08:00", 20), ("09:00", 90), ("10:00", 40), ("10:50", 300)):  # two until 11:00
        lead = make_lead(db, received_at=tashkent(a_week_ago, clock))
        make_event(db, lead, answered, after=timedelta(minutes=after))
    for clock in ("11:01", "12:00", "13:00", "15:00", "17:00", "23:00"):
        make_event(db, make_lead(db, received_at=tashkent(a_week_ago, clock)), answered)
    for clock in ("08:00", "09:00", "10:00"):
        lead = make_lead(db, received_at=tashkent("2026-12-22", clock))
    make_event(db, lead, occurred_at=tashkent("2026-12-22", "11:00"))
    refresh(db)
    tiles = rahbar.get("/overview", from_="2026-12-22", to="2026-12-22")["tiles"]
    until = "2026-12-15T06:00:00Z"
    leads, processed, keladi = tiles["leads"], tiles["processed_share"], tiles["week_keladi"]
    assert (leads["value"], leads["previous"], leads["change"]) == (3, 4, -0.25)
    assert (processed["value"], processed["previous"]) == (pytest.approx(1 / 3), 0.75)  # 08:20, 10:30, 10:40
    assert (keladi["value"], keladi["previous"]) == (0, 3)
    assert leads["previous_until"] == processed["previous_until"] == keladi["previous_until"] == until
    # Yesterday is over: it is compared with the whole day of the week before.
    over = rahbar.get("/overview", from_=a_week_ago, to=a_week_ago)["tiles"]["leads"]
    assert (over["value"], over["previous_until"]) == (10, None)


def test_tiles_follow_the_filters(rahbar: Panel, world: World) -> None:
    tiles = rahbar.get("/overview", course_id=world.smm, from_="2026-12-15", to="2026-12-21")["tiles"]
    # vali, again; the period is over, so it is compared with whole days
    assert tiles["leads"] == {**NOTHING, "value": 2, "previous": 0, "persons": 2}
    # today, yesterday and the weeks do not depend on the period, only on the other filters
    same = {"value": 1, "previous": 1, "change": 0.0}
    assert tiles["today_leads"] == {**same, "previous_until": YESTERDAY}  # bek; again
    assert tiles["week_keladi"] == {**same, "previous_until": LAST_WEEK}  # again; vali
    assert tiles["neglected"]["count"] == 0
    assert tiles["voucher_coverage"]["value"] == 1.0
    assert tiles["voucher_coverage"]["previous"] is None  # 0 / 0


def test_empty_database_shows_dashes_and_not_zeros(rahbar: Panel) -> None:
    overview = rahbar.get("/overview")
    assert (overview["as_of"], overview["statuses"], overview["series"]) == (None, None, [])
    assert overview["alerts"] == MISSING
    assert overview["tiles"] == {
        "today_leads": NOTHING,
        "week_keladi": NOTHING,
        "leads": {**NOTHING, "persons": None},
        "processed_share": NOTHING,
        "neglected": {"count": None, "hours": 3.0, "as_of": None, "unknown": 0},
        "voucher_coverage": {**NOTHING, "leads": None, "found": None, "to_check": None, "several": None},
        "not_admitted": None,
        "cost_per_lead": {"costs": [], "reason": "no_data", "first_day": None, "last_day": None, "gaps": []},
    }


def test_today_without_an_export_is_unknown(db: Session, rahbar: Panel) -> None:
    make_lead(db, received_at=tashkent("2026-12-21", "10:00"))
    db.commit()
    assert rahbar.get("/overview")["tiles"]["today_leads"] == {**NOTHING, "previous": 1}


def test_without_the_discussion_group_nobody_is_accused(db: Session, rahbar: Panel) -> None:
    """Only the channel was loaded. 303 leads "without an answer" would be an invention: marks and comments
    stand in the history of the discussion group, a file of its own.
    """
    for day in ("2026-12-15", "2026-12-21"):
        lead = make_lead(db, received_at=tashkent(day, "10:00"), course_id=make_course(db, day).id)
    refresh(db)
    overview = rahbar.get("/overview")
    tiles = overview["tiles"]
    assert (tiles["leads"]["value"], tiles["leads"]["persons"]) == (2, 2)
    unknown = (tiles["processed_share"]["value"], tiles["neglected"]["count"], tiles["week_keladi"]["value"])
    assert unknown == (None, None, None)
    assert (tiles["processed_share"]["previous"], tiles["week_keladi"]["previous"]) == (None, None)
    assert overview["statuses"] is None
    busy = [day for day in overview["series"] if day["leads"]]
    assert [(day["leads"], day["processed"], day["keladi"]) for day in busy] == [(1, None, None)] * 2
    assert _alerts(rahbar) == [("work_missing", "warning", None, {}, "import")]
    # The list behind the tile does not know better.
    assert rahbar.get("/leads", neglected=True)["total"] == 0
    assert {row["waiting_sec"] for row in rahbar.get("/leads")["items"]} == {None}

    make_event(db, lead, occurred_at=tashkent("2026-12-22", "09:00"))
    refresh(db)
    overview = rahbar.get("/overview")
    assert overview["tiles"]["processed_share"]["value"] == 0.5
    assert overview["tiles"]["neglected"]["count"] == rahbar.get("/leads", neglected=True)["total"] == 1
    assert _alerts(rahbar) == [("neglected_leads", "warning", 1, {"hours": 3.0}, "leads")]


def test_voucher_numbers_are_unknown_without_a_voucher_list(db: Session, rahbar: Panel) -> None:
    make_lead(db)
    refresh(db)
    overview = rahbar.get("/overview")
    coverage = {"leads": 1, "found": None, "to_check": None, "several": None}
    assert overview["tiles"]["voucher_coverage"] == {
        **NOTHING,
        **coverage,
        "previous_until": "2026-11-22T05:00:00Z",
    }
    assert overview["series"][-1]["in_voucher"] is None


def test_cost_of_a_lead(db: Session, rahbar: Panel, world: World) -> None:
    """The period has 7 leads, the one before 1. The reports end on the 21st: 4 leads came until then."""
    make_ad(db, date(2026, 12, 14), "10.00")
    make_ad(db, date(2026, 12, 21), "4.00")
    make_ad(db, date(2026, 11, 10), "2.00")
    make_ad(db, date(2026, 12, 15), "90000", currency="UZS")
    db.commit()
    assert rahbar.get("/overview")["tiles"]["cost_per_lead"] == {
        "costs": [
            {
                "currency": "USD",
                "spend": "14.00",
                "value": "3.50",
                "previous": "2.00",
                "change": 0.75,
                "per_keladi": "4.67",  # dilnoza, vali, again
            },
            {
                "currency": "UZS",
                "spend": "90000.00",
                "value": "22500.00",
                "previous": None,
                "change": None,
                "per_keladi": "30000.00",
            },
        ],
        "reason": None,
        "first_day": "2026-11-23",
        "last_day": "2026-12-21",
        "gaps": [],
    }
    by_district = rahbar.get("/overview", district_id=world.yunusobod)["tiles"]["cost_per_lead"]
    assert (by_district["costs"], by_district["reason"]) == ([], "not_attributable")


# ------------------------------------------------------------------------------------------------- chart
def test_series_of_thirty_days(rahbar: Panel, world: World) -> None:
    series = rahbar.get("/overview", from_="2026-12-01", to="2026-12-02")["series"]
    assert (len(series), series[0]["day"], series[-1]["day"]) == (30, "2026-11-23", "2026-12-22")
    assert [tuple(day.values()) for day in series if day["leads"]] == [
        # day, leads, processed, keladi, in the voucher system
        ("2026-12-14", 1, 1, 1, 1),
        ("2026-12-15", 1, 1, 1, 1),
        ("2026-12-21", 2, 1, 1, 1),
        ("2026-12-22", 3, 1, 0, 1),
    ]
    in_smm = rahbar.get("/overview", course_id=world.smm, source_id=world.meta)["series"]
    assert [(day["day"], day["leads"]) for day in in_smm if day["leads"]] == [
        ("2026-12-21", 1),  # again
        ("2026-12-22", 1),  # bek
    ]


# ------------------------------------------------------------------------------------------------ alerts
def test_alerts_about_leads_and_cards(db: Session, rahbar: Panel, world: World) -> None:
    assert rahbar.get("/overview")["alerts"][-5:] == MISSING
    assert _alerts(rahbar) == [
        ("neglected_leads", "warning", 2, {"hours": 3.0}, "leads"),
        ("unrecognized_cards", "warning", 1, {"share": 0.125}, "leads"),
        ("unknown_courses", "warning", 1, {"share": 0.125}, "settings"),
    ]
    # they are always about 30 days: on a day without neglected leads the older ones are still waiting
    assert rahbar.get("/overview", from_="2026-12-22")["tiles"]["neglected"]["count"] == 1
    for day in ("2026-12-22", "2026-12-14"):
        assert _alerts(rahbar, from_=day, to=day) == _alerts(rahbar)
    assert rahbar.get("/leads", neglected=True)["total"] == 2  # what the alert opens
    # 1 of 19 is more than 5 %, 1 of 20 is not
    for number in range(12):
        assert number < 11 or len(_alerts(rahbar)) == 3
        make_lead(db, received_at=tashkent("2026-12-22", "13:59"), course_id=world.massaj)
        db.commit()
    assert [code for code, *_ in _alerts(rahbar)] == ["neglected_leads"]
    save_section(db, "leads", {"neglect_hours": 5})
    db.commit()
    assert _alerts(rahbar) == [("neglected_leads", "warning", 2, {"hours": 5.0}, "leads")]


def test_nothing_is_wrong(db: Session, rahbar: Panel) -> None:
    make_lead(db, received_at=tashkent("2026-12-22", "14:59"), course_id=make_course(db).id)
    make_event(db, make_lead(db, received_at=tashkent("2026-01-01")))  # long ago: the operators do work
    db.commit()
    assert _alerts(rahbar) == []


def test_unknown_courses_are_those_that_the_settings_list(db: Session, open_panel: OpenPanel) -> None:
    """The alert leads to the page where such a text gets its course. "Bepul kurs" names none, so nobody could
    do anything about it there.
    """
    admin = open_panel(Role.ADMIN)
    texts = ["haydovchi", "Haydovchi", "bepul kurslar", "bepul kurs", "bepul kurs", "-"]
    for text in texts:
        make_lead(db, received_at=tashkent("2026-12-20"), raw_course=text)
    make_event(db, make_lead(db, received_at=tashkent("2026-12-20"), course_id=make_course(db).id))
    refresh(db)
    (listed,) = admin.get("/settings/unrecognized")["courses"]["items"]
    assert (listed["text"].lower(), listed["count"]) == ("haydovchi", 2)
    found = [alert for alert in _alerts(admin) if alert[0] == "unknown_courses"]
    assert found == [("unknown_courses", "warning", 2, {"share": pytest.approx(2 / 7)}, "settings")]
    # Without the course that somebody could enter there is no alert, although 4 of 5 leads have none.
    for lead in db.scalars(select(Lead).where(func.lower(Lead.raw_course) == "haydovchi")):
        db.delete(lead)
    db.commit()
    assert "unknown_courses" not in [alert[0] for alert in _alerts(admin)]


def _group(db: Session, code: str, held: int, attended: list[int], last_lesson: date) -> VoucherGroup:
    group = make_group(db, code, held_hours=held)
    for number, hours in enumerate(attended):
        student = make_citizen(db, f"Aliyev {code}{number}", group_id=group.id)
        make_attendance(db, student, last_lesson, str(hours))
    return group


def test_students_at_risk(db: Session, rahbar: Panel) -> None:
    december = date(2026, 12, 18)
    _group(db, "A", 120, [59, 20, 60], december)  # two are not admitted
    _group(db, "B", 120, [0], december)  # one more
    _group(db, "C", 80, [19, 39, 40], december)  # 19 + 40 < 60; 39 / 80 * 120 = 58.5; 40 / 80 * 120 = 60
    _group(db, "D", 120, [0, 0, 0], date(2026, 11, 17))  # the exam of this group was long ago: 31 days
    db.commit()
    assert _alerts(rahbar) == [
        ("students_not_admitted", "critical", 3, {"groups": 2}, "groups"),
        ("students_cannot_reach", "critical", 1, {"groups": 1}, "groups"),
        ("students_behind_pace", "warning", 1, {"groups": 1}, "groups"),
    ]
    assert rahbar.get("/overview")["tiles"]["not_admitted"] == 3
    # the groups have no course: an unrelated filter leaves a real zero
    assert rahbar.get("/overview", course_id=999)["tiles"]["not_admitted"] == 0
    save_section(db, "exam", {"recent_days": 31})
    db.commit()
    assert rahbar.get("/overview")["tiles"]["not_admitted"] == 6


def _batch(db: Session, kind: ImportKind | None, status: ImportStatus, at: datetime) -> None:
    db.add(ImportBatch(kind=kind, status=status, file_name="a", sha256="0", created_at=at, finished_at=at))


def test_state_of_the_imports(db: Session, rahbar: Panel, data_dir: Path) -> None:
    (data_dir / MARK).touch()  # the backups are fine
    done, failed = ImportStatus.DONE, ImportStatus.FAILED
    today, yesterday = tashkent("2026-12-22", "09:00"), tashkent("2026-12-21", "09:00")
    _batch(db, ImportKind.TELEGRAM, done, tashkent("2026-12-18", "00:30"))  # in UTC still the 17th
    _batch(db, ImportKind.TELEGRAM, failed, yesterday)
    _batch(db, ImportKind.TELEGRAM, failed, today)
    _batch(db, ImportKind.SHEET, failed, yesterday)
    _batch(db, ImportKind.SHEET, done, today)  # repeated successfully
    _batch(db, ImportKind.VOUCHER, done, tashkent("2026-12-15", "15:01"))  # a minute less than 7 days ago
    _batch(db, ImportKind.ADS, done, today)
    _batch(db, ImportKind.ATTENDANCE, failed, tashkent("2026-12-15", "14:59"))  # nobody will repeat it
    _batch(db, None, ImportStatus.UPLOADED, today)
    db.commit()
    assert _alerts(rahbar) == [
        ("import_failed", "warning", 2, {"source": "telegram"}, "import"),
        ("import_stale", "warning", None, {"source": "telegram", "days": 4}, "import"),
    ]
    missing = [a["params"] for a in rahbar.get("/overview")["alerts"] if a["code"] == "import_missing"]
    assert missing == [{"source": "attendance"}]


def test_files_that_could_not_be_recognised(db: Session, rahbar: Panel) -> None:
    morning, noon = tashkent("2026-12-22", "09:00"), tashkent("2026-12-22", "12:00")
    _batch(db, ImportKind.ADS, ImportStatus.DONE, morning)
    _batch(db, None, ImportStatus.FAILED, noon)
    db.commit()
    assert _alerts(rahbar) == [("import_failed", "warning", 1, {}, "import")]
    _batch(db, ImportKind.TELEGRAM, ImportStatus.DONE, noon + timedelta(minutes=5))  # the right file
    db.commit()
    assert _alerts(rahbar) == []


def test_backups_that_have_stopped(db: Session, rahbar: Panel, data_dir: Path) -> None:
    now = tashkent("2026-12-22", "15:00")
    for days in 0, 6:
        _batch(db, ImportKind.ADS, ImportStatus.DONE, now - timedelta(days=days))
    db.commit()
    assert _alerts(rahbar) == []  # the panel is still being set up
    _batch(db, ImportKind.ADS, ImportStatus.DONE, now - timedelta(days=8))
    db.commit()
    assert _alerts(rahbar) == [("backup_missing", "warning", None, {}, None)]

    for days, alerts in (1, []), (3, [("backup_stale", "warning", None, {"days": 3}, None)]):
        moment = (now - timedelta(days=days, hours=1)).timestamp()
        (data_dir / MARK).touch()
        os.utime(data_dir / MARK, (moment, moment))
        assert _alerts(rahbar) == alerts


# ---------------------------------------------------------------------------------------- for an operator
def test_operator_gets_his_own_work(aziza: Panel, world: World) -> None:
    overview, same = aziza.get("/overview"), {"value": 1, "previous": 1, "change": 0.0}
    assert overview["tiles"] == {
        # nodira; yesterday at this time Aziza had not called "again" yet
        "today_leads": {"value": 1, "previous": 0, "previous_until": YESTERDAY, "change": None},
        "week_keladi": {**same, "previous_until": LAST_WEEK},  # again; dilnoza
        "leads": {"value": 3, "previous": 1, "previous_until": BEFORE, "change": 2.0, "persons": 2},
        "processed_share": {**NOTHING, "previous_until": BEFORE},  # it would always be 100 %
        "neglected": {"count": None, "hours": 3.0, "as_of": AS_OF, "unknown": 0},  # and this always 0
        "voucher_coverage": {
            "value": 1.0,
            "previous": 1.0,
            "previous_until": BEFORE,
            "change": 0.0,
            "leads": 3,
            "found": 3,
            "to_check": 1,
            "several": 0,
        },
        "not_admitted": None,
        "cost_per_lead": None,
    }
    assert overview["alerts"] == []
    work = overview["work"]
    # again, nodira
    assert work["today"] == {"value": 2, "previous": 0, "previous_until": YESTERDAY, "change": None}
    assert work["week_keladi"] == {**same, "previous_until": LAST_WEEK}  # again; dilnoza
    assert work["handled"] == {"value": 3, "previous": 1, "previous_until": BEFORE, "change": 2.0}
    assert work["period"] == aziza.get("/operators")["total"]
    assert (len(work["series"]), work["series"][-1]["day"]) == (30, "2026-12-22")
    assert [(day["day"], day["handled"]) for day in work["series"] if day["handled"]] == [
        ("2026-12-14", 1),
        ("2026-12-22", 2),
    ]


def test_operator_gets_no_students_money_or_imports(db: Session, open_panel: OpenPanel, world: World) -> None:
    _group(db, "A", 120, [0], date(2026, 12, 18))
    make_ad(db, date(2026, 12, 14), "10.00")
    _batch(db, ImportKind.VOUCHER, ImportStatus.FAILED, tashkent("2026-12-22", "09:00"))
    for _ in range(3):
        make_lead(db, "", received_at=tashkent("2026-12-22", "10:00"), parse_state=ParseState.UNRECOGNIZED)
    db.commit()
    overview = open_panel("operator", operator_id=world.malika).get("/overview")
    assert overview["alerts"] == []
    assert (overview["tiles"]["not_admitted"], overview["tiles"]["cost_per_lead"]) == (None, None)


def test_manager_can_look_at_one_operator(rahbar: Panel, aziza: Panel, world: World) -> None:
    """The same numbers as the operator himself sees, and still the alerts that concern everybody."""
    own, seen = aziza.get("/overview"), rahbar.get("/overview", operator_id=world.aziza)
    assert seen["work"] == own["work"]
    assert seen["tiles"]["processed_share"] == {**NOTHING, "previous_until": BEFORE}
    assert seen["tiles"]["neglected"]["count"] is None
    assert seen["tiles"]["leads"] == own["tiles"]["leads"]
    assert seen["tiles"]["cost_per_lead"]["reason"] == "not_attributable"
    assert seen["alerts"] == MISSING


def test_operator_without_work_in_a_quiet_time(db: Session, open_panel: OpenPanel, world: World) -> None:
    newcomer = open_panel("operator", operator_id=world.owner)
    work = newcomer.get("/overview", from_="2026-01-01", to="2026-01-31")["work"]
    assert work["period"] is None  # nobody did anything in January
    assert work["handled"] == NOTHING
    # others did work today
    assert work["today"] == {"value": 0, "previous": 0, "previous_until": YESTERDAY, "change": None}
