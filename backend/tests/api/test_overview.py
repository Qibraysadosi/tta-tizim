"""The home page: tiles, the chart, alerts, and what an operator gets instead."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.models import ImportBatch, VoucherGroup
from app.models.enums import ImportKind, ImportStatus, LeadStatus, ParseState
from app.services.app_settings import save_section
from tests.api.conftest import OpenPanel, Panel
from tests.api.world import AS_OF, World, refresh
from tests.factories import (
    make_ad,
    make_attendance,
    make_citizen,
    make_course,
    make_group,
    make_lead,
    tashkent,
)

NOTHING = {"value": None, "previous": None, "change": None}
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


def _alerts(panel: Panel, **params: Any) -> list[tuple[str, str, int | None, dict[str, Any], str]]:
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
        "today_leads": {"value": 3, "previous": 2, "change": 0.5},  # jasur, nodira, bek; again, malika
        "week_keladi": {"value": 1, "previous": 2, "change": -0.5},  # again; dilnoza, vali
        "leads": {"value": 7, "previous": 1, "change": 6.0, "persons": 6},
        "processed_share": {"value": 4 / 7, "previous": 1.0, "change": pytest.approx(-3 / 7)},
        "neglected": {"count": 2, "hours": 3.0},  # malika, jasur
        "voucher_coverage": {
            "value": 4 / 7,
            "previous": 1.0,
            "change": pytest.approx(-3 / 7),
            "leads": 7,
            "found": 4,
            "to_check": 1,
        },
        "not_admitted": None,  # no attendance yet
        "cost_per_lead": {"costs": [], "reason": "no_data", "first_day": None, "last_day": None},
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
        make_lead(db, received_at=tashkent(day), current_status=LeadStatus.KELADI)
    db.commit()
    assert rahbar.get("/overview")["tiles"]["week_keladi"] == {"value": 1, "previous": 1, "change": 0.0}


def test_tiles_follow_the_filters(rahbar: Panel, world: World) -> None:
    tiles = rahbar.get("/overview", course_id=world.smm, from_="2026-12-15", to="2026-12-21")["tiles"]
    assert tiles["leads"] == {"value": 2, "previous": 0, "change": None, "persons": 2}  # vali, again
    # today, yesterday and the weeks do not depend on the period, only on the other filters
    assert tiles["today_leads"] == {"value": 1, "previous": 1, "change": 0.0}  # bek; again
    assert tiles["week_keladi"] == {"value": 1, "previous": 1, "change": 0.0}  # again; vali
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
        "neglected": {"count": None, "hours": 3.0},
        "voucher_coverage": {**NOTHING, "leads": None, "found": None, "to_check": None},
        "not_admitted": None,
        "cost_per_lead": {"costs": [], "reason": "no_data", "first_day": None, "last_day": None},
    }


def test_today_without_an_export_is_unknown(db: Session, rahbar: Panel) -> None:
    make_lead(db, received_at=tashkent("2026-12-21", "10:00"))
    db.commit()
    assert rahbar.get("/overview")["tiles"]["today_leads"] == {"value": None, "previous": 1, "change": None}


def test_voucher_numbers_are_unknown_without_a_voucher_list(db: Session, rahbar: Panel) -> None:
    make_lead(db)
    refresh(db)
    overview = rahbar.get("/overview")
    coverage = {**NOTHING, "leads": 1, "found": None, "to_check": None}
    assert overview["tiles"]["voucher_coverage"] == coverage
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
            {"currency": "USD", "spend": "14.00", "value": "3.50", "previous": "2.00", "change": 0.75},
            {"currency": "UZS", "spend": "90000.00", "value": "22500.00", "previous": None, "change": None},
        ],
        "reason": None,
        "first_day": "2026-11-23",
        "last_day": "2026-12-21",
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
    # the first one follows the period like its tile, but a day has too few cards to judge them
    today = _alerts(rahbar, from_="2026-12-22")
    assert today[0] == ("neglected_leads", "warning", 1, {"hours": 3.0}, "leads")
    assert today[1:] == _alerts(rahbar)[1:]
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
    db.commit()
    assert _alerts(rahbar) == []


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


def test_state_of_the_imports(db: Session, rahbar: Panel) -> None:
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


# ---------------------------------------------------------------------------------------- for an operator
def test_operator_gets_his_own_work(aziza: Panel, world: World) -> None:
    overview = aziza.get("/overview")
    assert overview["tiles"] == {
        "today_leads": {"value": 1, "previous": 1, "change": 0.0},  # nodira; again
        "week_keladi": {"value": 1, "previous": 1, "change": 0.0},  # again; dilnoza
        "leads": {"value": 3, "previous": 1, "change": 2.0, "persons": 2},
        "processed_share": NOTHING,  # it would always be 100 %
        "neglected": {"count": None, "hours": 3.0},  # and this always 0
        "voucher_coverage": {
            "value": 1.0,
            "previous": 1.0,
            "change": 0.0,
            "leads": 3,
            "found": 3,
            "to_check": 1,
        },
        "not_admitted": None,
        "cost_per_lead": None,
    }
    assert overview["alerts"] == []
    work = overview["work"]
    assert work["today"] == {"value": 2, "previous": 0, "change": None}  # again, nodira
    assert work["week_keladi"] == {"value": 1, "previous": 1, "change": 0.0}  # again; dilnoza
    assert work["handled"] == {"value": 3, "previous": 1, "change": 2.0}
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
    assert seen["tiles"]["processed_share"] == NOTHING
    assert seen["tiles"]["neglected"]["count"] is None
    assert seen["tiles"]["leads"] == own["tiles"]["leads"]
    assert seen["tiles"]["cost_per_lead"]["reason"] == "not_attributable"
    assert seen["alerts"] == MISSING


def test_operator_without_work_in_a_quiet_time(db: Session, open_panel: OpenPanel, world: World) -> None:
    newcomer = open_panel("operator", operator_id=world.owner)
    work = newcomer.get("/overview", from_="2026-01-01", to="2026-01-31")["work"]
    assert work["period"] is None  # nobody did anything in January
    assert work["handled"] == NOTHING
    assert work["today"] == {"value": 0, "previous": 0, "change": None}  # others did work today
