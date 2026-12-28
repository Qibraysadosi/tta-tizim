"""Spend, costs per lead and campaigns.

The test world has 7 leads in December; 4 of them came until the 21st, the last day of the reports: dilnoza,
vali, again ("keladi" and in the voucher system) and malika.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from sqlalchemy.orm import Session

from tests.api.conftest import Panel
from tests.api.world import World
from tests.factories import make_ad, make_lead, tashkent

NO_COSTS: dict[str, Any] = {"costs": [], "first_day": None, "last_day": None, "gaps": []}


@pytest.fixture
def spent(db: Session, world: World) -> None:
    first = {"campaign": "Lid | Massaj", "ad_set": "22-45", "course_id": world.massaj}
    make_ad(db, date(2026, 12, 14), "10", **first, impressions=1000, clicks=50, reported_leads=4)
    make_ad(db, date(2026, 12, 15), "5.5", **first, impressions=600, clicks=30, reported_leads=1)
    make_ad(db, date(2026, 12, 21), "4.5", campaign="Lid | Massaj", ad_set="Yaqin", course_id=world.massaj)
    make_ad(db, date(2026, 12, 21), "130000", campaign="Umumiy", currency="UZS")
    make_ad(db, date(2026, 11, 10), "3", campaign="Kuz")
    db.commit()


def test_costs(rahbar: Panel, spent: None) -> None:
    ads = rahbar.get("/ads")
    assert ads["period"] == {"first_day": "2026-11-23", "last_day": "2026-12-22"}
    assert ads["summary"] == {
        "costs": [
            {
                "currency": "USD",
                "spend": "20.00",
                "per_lead": "5.00",  # 20 / 4
                "per_keladi": "6.67",  # 20 / 3
                "per_voucher": "6.67",
            },
            {
                "currency": "UZS",
                "spend": "130000.00",
                "per_lead": "32500.00",
                "per_keladi": "43333.33",
                "per_voucher": "43333.33",
            },
        ],
        "reason": None,
        "first_day": "2026-11-23",
        "last_day": "2026-12-21",
        "gaps": [],
    }
    assert ads["leads"] == {"leads": 4, "keladi": 3, "found": 3, "to_check": 0, "several": 0}
    assert ads["previous_period"] == {"first_day": "2026-10-24", "last_day": "2026-11-22"}
    (before,) = ads["previous"]["costs"]
    assert (before["spend"], before["per_lead"]) == ("3.00", "3.00")


def test_day_by_day(rahbar: Panel, spent: None) -> None:
    days = rahbar.get("/ads", from_="2026-12-20", to="2026-12-22")["days"]
    assert days == [
        {"day": "2026-12-20", "leads": 0, "spend": {"USD": "0.00", "UZS": "0.00"}},
        {"day": "2026-12-21", "leads": 2, "spend": {"USD": "4.50", "UZS": "130000.00"}},
        {"day": "2026-12-22", "leads": 3, "spend": {"USD": None, "UZS": None}},  # not reported yet
    ]


def test_campaigns(rahbar: Panel, spent: None) -> None:
    campaigns = rahbar.get("/ads", from_="2026-12-14", to="2026-12-15")["campaigns"]
    assert campaigns == [
        {
            "campaign": "Lid | Massaj",
            "ad_set": None,
            "currency": "USD",
            "spend": "15.50",
            "impressions": 1600,
            "clicks": 80,
            "click_rate": 0.05,
            "reported_leads": 5,
            "per_reported_lead": "3.10",
        }
    ]
    names = [
        (row["campaign"], row["ad_set"], row["spend"], row["clicks"])
        for row in rahbar.get("/ads", by_ad_set=True)["campaigns"]
    ]
    assert names == [
        ("Lid | Massaj", "22-45", "15.50", 80),
        ("Lid | Massaj", "Yaqin", "4.50", None),
        ("Umumiy", None, "130000.00", None),
    ]


def test_course_filter(rahbar: Panel, world: World, spent: None) -> None:
    ads = rahbar.get("/ads", course_id=world.massaj)
    (costs,) = ads["summary"]["costs"]
    assert (costs["spend"], costs["per_lead"]) == ("20.00", "10.00")  # dilnoza, malika
    assert ads["leads"] == {"leads": 2, "keladi": 1, "found": 1, "to_check": 0, "several": 0}
    assert rahbar.get("/ads", course_id=world.smm)["summary"] == {**NO_COSTS, "reason": "no_data"}


def test_filters_that_reports_know_nothing_about(rahbar: Panel, world: World, spent: None) -> None:
    for filters in (
        {"district_id": world.yunusobod},
        {"operator_id": world.aziza},
        {"source_id": world.site},
        {"course_id": 0},
    ):
        ads = rahbar.get("/ads", **filters)
        assert ads["summary"] == ads["previous"] == {**NO_COSTS, "reason": "not_attributable"}
        assert (ads["leads"], ads["days"], ads["campaigns"]) == (None, [], [])


def test_the_report_is_newer_than_the_leads(db: Session, rahbar: Panel) -> None:
    make_ad(db, date(2026, 12, 14), "10")
    make_ad(db, date(2026, 12, 16), "90")
    db.commit()
    nothing = {**NO_COSTS, "reason": "leads_not_loaded"}
    ads = rahbar.get("/ads")
    assert ads["summary"] == nothing
    assert (ads["leads"], ads["days"], ads["campaigns"]) == (None, [], [])

    make_lead(db, received_at=tashkent("2026-12-14", "18:00"))
    db.commit()
    ads = rahbar.get("/ads", from_="2026-12-13", to="2026-12-16")
    (costs,) = ads["summary"]["costs"]
    assert (costs["spend"], costs["per_lead"], costs["per_keladi"]) == ("10.00", "10.00", None)
    assert (ads["summary"]["first_day"], ads["summary"]["last_day"]) == ("2026-12-14", "2026-12-14")
    # Nobody knows yet what the operators have done with this lead.
    assert ads["leads"] == {"leads": 1, "keladi": None, "found": None, "to_check": None, "several": None}
    assert [day["spend"] for day in ads["days"]] == [
        {"USD": None},
        {"USD": "10.00"},
        {"USD": None},
        {"USD": None},
    ]
    assert [row["spend"] for row in ads["campaigns"]] == ["10.00"]
    assert rahbar.get("/ads", from_="2026-12-15")["summary"] == nothing


def test_before_the_first_report(rahbar: Panel, world: World) -> None:
    ads = rahbar.get("/ads")
    assert ads["summary"] == {**NO_COSTS, "reason": "no_data"}
    assert (ads["leads"], ads["days"], ads["campaigns"]) == (None, [], [])
