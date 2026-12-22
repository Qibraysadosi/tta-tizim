"""Work of the operators, by the day of the work."""

from __future__ import annotations

from typing import Any

import pytest

from tests.api.conftest import Panel
from tests.api.world import World

STATUSES = {"keladi": 0, "oylayapti": 0, "kotarmadi": 0, "rad_etdi": 0, "raqam_yoq": 0, "none": 0}


def _durations(average: float, median: float, p90: float) -> dict[str, Any]:
    """The answers of the test world all fall into working hours, so both kinds of time are equal."""
    values = {"average": average, "median": median, "p90": pytest.approx(p90)}
    return {"calendar": values, "working": values}


AZIZA = {
    "handled": 3,  # dilnoza, again, nodira
    "statuses": {**STATUSES, "keladi": 2, "rad_etdi": 1},
    "comments": 1,
    "response": {"leads": 2, **_durations(1200, 1200, 1680)},  # 600 and 1800 seconds
}


def test_table(rahbar: Panel, world: World) -> None:
    table = rahbar.get("/operators")
    assert table["period"] == {"first_day": "2026-11-23", "last_day": "2026-12-22"}
    assert table["rows"] == [
        {"operator": {"id": world.aziza, "name": "Aziza"}, "work": AZIZA},
        {
            "operator": {"id": world.malika, "name": "Malika"},
            "work": {
                "handled": 2,  # vali, again
                "statuses": {**STATUSES, "keladi": 1, "kotarmadi": 1},
                "comments": 0,
                "response": {"leads": 2, **_durations(2700, 2700, 3420)},  # 1800 and 3600 seconds
            },
        },
        {
            "operator": None,  # the stranger who wrote under vali
            "work": {
                "handled": 1,
                "statuses": {**STATUSES, "none": 1},
                "comments": 1,
                "response": {
                    "leads": 0,
                    "calendar": {"average": None, "median": None, "p90": None},
                    "working": {"average": None, "median": None, "p90": None},
                },
            },
        },
    ]
    assert table["total"] == {
        "handled": 4,  # every lead once
        "statuses": {**STATUSES, "keladi": 3, "rad_etdi": 1},
        "comments": 2,
        "response": {"leads": 4, **_durations(1950, 1800, 3060)},
    }


def test_operator_gets_only_his_own_row(aziza: Panel, world: World) -> None:
    table = aziza.get("/operators")
    assert table["rows"] == [{"operator": {"id": world.aziza, "name": "Aziza"}, "work": AZIZA}]
    assert table["total"] == AZIZA
    daily = aziza.get("/operators/daily", operator_id=world.malika)
    assert [row["operator"]["name"] for row in daily["operators"]] == ["Aziza"]


def test_period_without_work(rahbar: Panel, world: World) -> None:
    january = {"from_": "2026-01-01", "to": "2026-01-31"}
    table = rahbar.get("/operators", **january)
    assert (table["rows"], table["total"]) == ([], None)
    daily = rahbar.get("/operators/daily", **january)
    assert (daily["total"], daily["operators"]) == ([], [])


def test_day_by_day(rahbar: Panel, world: World) -> None:
    daily = rahbar.get("/operators/daily", from_="2026-12-14", to="2026-12-22")
    assert daily["period"] == {"first_day": "2026-12-14", "last_day": "2026-12-22"}
    assert [(day["day"], day["handled"]) for day in daily["total"]] == [
        ("2026-12-14", 1),
        ("2026-12-15", 1),
        ("2026-12-16", 1),
        ("2026-12-17", 0),
        ("2026-12-18", 0),
        ("2026-12-19", 0),
        ("2026-12-20", 0),
        ("2026-12-21", 1),
        ("2026-12-22", 2),
    ]
    assert daily["total"][-1]["statuses"] == {**STATUSES, "keladi": 1, "rad_etdi": 1}
    worked = {
        row["operator"] and row["operator"]["name"]: [
            (day["day"], day["handled"], day["keladi"]) for day in row["days"] if day["handled"]
        ]
        for row in daily["operators"]
    }
    assert list(worked) == ["Aziza", "Malika", None]  # by name, the unknown one last
    assert worked == {
        "Aziza": [("2026-12-14", 1, 1), ("2026-12-22", 2, 1)],
        "Malika": [("2026-12-15", 1, 1), ("2026-12-21", 1, 0)],
        None: [("2026-12-16", 1, 0)],
    }
    assert {len(row["days"]) for row in daily["operators"]} == {9}


def test_both_ways_to_count_the_days_agree(rahbar: Panel, world: World) -> None:
    """Without filters on the leads the numbers are read from `kpi_daily`, otherwise they are counted."""
    every_course = {"course_id": [0, world.massaj, world.smm]}
    for operators in ({}, {"operator_id": world.aziza}, {"operator_id": [0, world.malika]}):
        ready = rahbar.get("/operators/daily", **operators)
        assert rahbar.get("/operators/daily", **operators, **every_course) == ready
        assert ready["operators"]


def test_days_follow_the_filters_on_leads(rahbar: Panel, world: World) -> None:
    daily = rahbar.get("/operators/daily", course_id=world.massaj)
    assert [
        (row["operator"]["name"], sum(day["handled"] for day in row["days"])) for row in daily["operators"]
    ] == [
        ("Aziza", 2)  # dilnoza, nodira
    ]
