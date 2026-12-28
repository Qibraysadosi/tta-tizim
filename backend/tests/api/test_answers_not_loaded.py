"""Only the export of the channel is renewed: the answers to its new leads are not loaded yet.

Everything goes the way of the user: files are uploaded and the pages are asked. Now is Tuesday, 15:00.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.enums import Role, SourceCode
from tests.api.conftest import Panel
from tests.auth.helpers import bearer
from tests.factories import make_source, make_user
from tests.leads.exports import AZIZA, SECOND, Channel, Chat, Group, card, encode, reaction

HOUR, DAY = 60, 24 * 60  # the exports count in minutes, from Monday 10:00
Leads = dict[str, float]  # when each of them arrived
# At 10:00 (answered at 10:30), 11:00 and 17:00; the next day at 9:00, 10:00 and 14:30.
MONDAY: Leads = {"Aliyev Vali": 0, "Karimova Lola": 1 * HOUR, "Olimov Bek": 7 * HOUR}
TUESDAY: Leads = {"Saidova Nodira": DAY - 1 * HOUR, "Umarov Jasur": DAY, "Qodirova Malika": DAY + 4.5 * HOUR}
Load = Callable[[Chat], None]


def _channel(leads: Leads) -> Channel:
    channel = Channel()
    for number, (name, minute) in enumerate(leads.items(), start=1):
        channel.post(number, minute, card(name, number))
    return channel


def _group(leads: Leads, *, answered: tuple[str, float], last: float) -> Group:
    group, (somebody, minute) = Group(), answered
    for number, (name, arrival) in enumerate(leads.items(), start=101):
        reactions = [reaction("👍", (AZIZA, minute))] if name == somebody else []
        group.copy(number, arrival + SECOND, card(name, number - 100), reactions=reactions)
    return group.add(200, last, "Hammaga salom", by=AZIZA)


@pytest.fixture
def admin(client: TestClient, db: Session) -> Panel:
    user = make_user(db, Role.ADMIN)
    db.commit()
    return Panel(client, user)


@pytest.fixture
def load(client: TestClient, db: Session) -> Load:
    for code in SourceCode:
        make_source(db, code)
    headers = bearer(make_user(db, Role.ADMIN))
    db.commit()

    def upload(chat: Chat) -> None:
        answer = client.post("/api/imports", files={"file": ("result.json", encode(chat))}, headers=headers)
        batch = client.get(f"/api/imports/{answer.json()['id']}", headers=headers).json()
        assert batch["status"] == "done", batch

    return upload


def _alerts(admin: Panel) -> dict[str, tuple[int, Any]]:
    return {a["code"]: (a["count"], a["params"].get("as_of")) for a in admin.get("/overview")["alerts"]}


def test_new_leads_are_not_neglected_before_their_answers_are_loaded(admin: Panel, load: Load) -> None:
    load(_channel(MONDAY))
    load(_group(MONDAY, answered=("Aliyev Vali", 30), last=7.5 * HOUR))  # until 17:30
    tile = admin.get("/overview")["tiles"]["neglected"]
    # The lead of 11:00 had waited for six hours when the data ended with the lead of 17:00.
    assert tile == {"count": 1, "hours": 3.0, "as_of": "2026-12-21T12:00:00Z", "unknown": 0}
    assert _alerts(admin)["neglected_leads"] == (1, None)

    # On Tuesday only the channel is exported. Three more leads look untouched for longer than three hours.
    load(_channel(MONDAY | TUESDAY))
    until = "2026-12-21T12:30:00Z"  # the last message of the group
    overview, alerts = admin.get("/overview"), _alerts(admin)
    assert overview["as_of"] == "2026-12-22T09:30:00Z"  # the lead of 14:30
    assert overview["tiles"]["neglected"] == {"count": 1, "hours": 3.0, "as_of": until, "unknown": 3}
    assert (alerts["neglected_leads"], alerts["work_outdated"]) == ((1, None), (3, f"{until[:-1]}+00:00"))
    # One of the three leads that came until then was answered, and one is "keladi": not one of six.
    processed, keladi = overview["tiles"]["processed_share"], overview["tiles"]["week_keladi"]
    assert (processed["value"], processed["previous_until"]) == (1 / 3, "2026-11-21T12:30:00Z")
    assert (keladi["value"], keladi["previous_until"]) == (1, "2026-12-14T12:30:00Z")
    days = [(day["day"], day["leads"], day["processed"], day["keladi"]) for day in overview["series"]]
    assert days[-2:] == [("2026-12-21", 3, 1, 1), ("2026-12-22", 3, None, None)]
    assert overview["statuses"]["none"] == 5

    # All leads of today came after the last answer: "0 neglected" or "0 % answered" would be a guess.
    today = admin.get("/overview", from_="2026-12-22", to="2026-12-22")
    neglected, share = today["tiles"]["neglected"], today["tiles"]["processed_share"]
    assert (neglected["count"], neglected["unknown"], share["value"]) == (None, 2, None)
    assert (today["statuses"], today["tiles"]["leads"]["value"]) == (None, 3)
    funnel = admin.get("/funnel", from_="2026-12-22", to="2026-12-22")["stages"]
    assert [stage["count"] for stage in funnel[:3]] == [3, None, None]  # leads, processed, "keladi"

    page = admin.get("/leads", neglected=True)
    assert [lead["full_name"] for lead in page["items"]] == ["Karimova Lola"]
    assert (page["total"], page["unknown"], page["as_of"]) == (1, 3, until)

    # The group follows: one of the three had been called.
    load(_group(MONDAY | TUESDAY, answered=("Saidova Nodira", DAY), last=DAY + 4.6 * HOUR))
    tile = admin.get("/overview")["tiles"]["neglected"]
    assert tile == {"count": 3, "hours": 3.0, "as_of": "2026-12-22T09:30:00Z", "unknown": 0}
    assert "work_outdated" not in _alerts(admin)


def test_the_card_of_a_lead_does_not_say_that_nobody_has_answered(admin: Panel, load: Load) -> None:
    load(_channel(MONDAY))
    load(_group(MONDAY, answered=("Aliyev Vali", 30), last=7.5 * HOUR))
    load(_channel(MONDAY | TUESDAY))
    leads = {lead["received_at"]: lead for lead in admin.get("/leads")["items"]}
    evening, morning = leads["2026-12-21T12:00:00Z"], leads["2026-12-22T04:00:00Z"]
    # At 17:30, where the answers end, the lead of 17:00 had been waiting for half an hour.
    assert (evening["waiting_sec"], evening["is_neglected"]) == (1800, False)
    assert (morning["waiting_sec"], morning["is_neglected"], morning["is_processed"]) == (None, False, False)
    assert admin.get(f"/leads/{evening['id']}")["is_work_known"] is True
    assert admin.get(f"/leads/{morning['id']}")["is_work_known"] is False
