"""The common filters: default period, bad values, what an operator is limited to."""

from __future__ import annotations

from typing import Any

import pytest

from app.models.enums import Role
from tests.api.conftest import OpenPanel, Panel
from tests.api.world import World


def _period(panel: Panel, **params: Any) -> tuple[str, str]:
    period = panel.get("/quality", **params)["period"]
    return period["first_day"], period["last_day"]


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({}, ("2026-11-23", "2026-12-22")),  # 30 days with today
        ({"from_": "2026-12-14", "to": "2026-12-20"}, ("2026-12-14", "2026-12-20")),
        ({"from_": "2026-12-22"}, ("2026-12-22", "2026-12-22")),
        ({"to": "2026-03-01"}, ("2026-01-31", "2026-03-01")),  # 1 + 28 + 1 = 30 days
        ({"from_": "2024-12-22", "to": "2026-12-22"}, ("2024-12-22", "2026-12-22")),  # 731 days
    ],
)
def test_period(rahbar: Panel, params: dict[str, str], expected: tuple[str, str]) -> None:
    assert _period(rahbar, **params) == expected


@pytest.mark.parametrize(
    ("params", "code", "details"),
    [
        ({"from_": "2026-12-23"}, "period_reversed", {}),  # nothing is known about tomorrow
        ({"from_": "2026-12-02", "to": "2026-12-01"}, "period_reversed", {}),
        ({"from_": "2024-12-21", "to": "2026-12-22"}, "period_too_long", {"max_days": 731}),
    ],
)
def test_impossible_period(rahbar: Panel, params: dict[str, str], code: str, details: dict[str, int]) -> None:
    assert rahbar.refused("/quality", **params) == (422, code, details)


@pytest.mark.parametrize(
    "params",
    [
        {"from_": "22.12.2026"},
        {"to": "2026-02-30"},
        {"to": "1999-12-31"},
        {"course_id": "massaj"},
        {"course_id": -1},
        {"operator_id": 2**31},
        {"source_id": 0},  # every lead has a source
        {"district_id": list(range(301))},
    ],
)
def test_wrong_values(rahbar: Panel, params: dict[str, Any]) -> None:
    assert rahbar.status("/quality", **params) == 422


def test_every_filter_reaches_the_numbers(rahbar: Panel, world: World) -> None:
    def leads(**params: Any) -> list[int]:
        return sorted(row["id"] for row in rahbar.get("/leads", **params)["items"])

    w = world
    assert leads() == sorted([w.dilnoza, w.vali, w.again, w.malika_lead, w.jasur, w.nodira, w.bek])
    assert leads(from_="2026-12-15", to="2026-12-21") == sorted([w.vali, w.again, w.malika_lead])
    assert leads(course_id=w.massaj) == sorted([w.dilnoza, w.malika_lead, w.nodira])
    assert leads(course_id=0) == [w.jasur]
    assert leads(course_id=[0, w.smm]) == sorted([w.jasur, w.vali, w.again, w.bek])
    assert leads(district_id=w.chilonzor) == sorted([w.vali, w.jasur])
    assert leads(district_id=0) == sorted([w.malika_lead, w.bek])
    assert leads(source_id=w.site) == sorted([w.vali, w.nodira])
    assert leads(operator_id=w.malika) == sorted([w.vali, w.again])
    assert leads(operator_id=0) == [w.vali]
    assert leads(operator_id=w.owner) == []  # his work is not counted
    assert leads(course_id=w.massaj, source_id=w.meta, district_id=w.yunusobod) == [w.dilnoza]
    assert leads(course_id=999) == []


def test_operator_is_limited_to_himself(aziza: Panel, world: World) -> None:
    own = {world.dilnoza, world.again, world.nodira}
    for wish in ({}, {"operator_id": world.malika}, {"operator_id": [0, world.malika]}):
        assert {row["id"] for row in aziza.get("/leads", **wish)["items"]} == own
        assert [row["operator"]["name"] for row in aziza.get("/operators", **wish)["rows"]] == ["Aziza"]


def test_account_without_an_operator_gets_nothing(open_panel: OpenPanel, world: World) -> None:
    lost = open_panel(Role.OPERATOR)
    for path in ("/meta", "/overview", "/leads", f"/leads/{world.dilnoza}", "/operators", "/operators/daily"):
        assert lost.refused(path) == (403, "operator_not_linked", {})
