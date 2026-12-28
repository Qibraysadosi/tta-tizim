"""An operator sees "+998 90 *** ** 67" and may look for a whole number, but not try all of them."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utc_now
from app.models import AuditLog
from app.models.enums import Role
from app.services import phone_search
from tests.api.conftest import OpenPanel, Panel
from tests.api.world import World
from tests.factories import phone


@pytest.fixture
def tired(aziza: Panel) -> Panel:
    """Aziza after thirty searches for other people's numbers."""
    for number in range(phone_search.ALLOWED):
        assert aziza.get("/leads", q=phone(5000 + number))["total"] == 0
    return aziza


def test_only_so_many_numbers_in_ten_minutes(
    tired: Panel, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    status, code, params = tired.refused("/leads", q=phone(1))
    assert (status, code) == (429, "too_many_searches")
    assert 0 < params["retry_after_seconds"] <= 600
    monkeypatch.setattr(phone_search, "utc_now", lambda: utc_now() + timedelta(minutes=10, seconds=1))
    assert tired.get("/leads", q=phone(1))["total"] == 2  # dilnoza, again


def test_what_is_no_new_attempt(tired: Panel, world: World) -> None:
    for search in ("Dilnoza", "000001"):  # a name; a part of a number, which finds nobody anyway
        assert tired.status("/leads", q=search) == 200
    # The next page, a refresh, another spelling: the same number as before.
    assert tired.status("/leads", q=phone(5000), page=2) == 200
    assert tired.status("/leads", q="00 000-50-00") == 200


def test_digits_that_the_search_ignores_are_not_counted(aziza: Panel, world: World, db: Session) -> None:
    """Mixed into a number they made several different ones look like the same attempt."""
    assert aziza.get("/leads", q="٠٠٠٠٠٠٠٠١")["total"] == 0
    assert db.scalar(select(AuditLog).where(AuditLog.action == phone_search.ACTION)) is None


def test_everybody_has_a_count_of_their_own(tired: Panel, open_panel: OpenPanel, world: World) -> None:
    malika = open_panel(Role.OPERATOR, operator_id=world.malika)
    assert malika.get("/leads", q=phone(1))["total"] == 1  # again
    # Whoever sees every number anyway has nothing to find out.
    rahbar = open_panel(Role.RAHBAR)
    for number in range(phone_search.ALLOWED + 1):
        assert rahbar.status("/leads", q=phone(6000 + number)) == 200


def test_the_trail_tells_of_the_search_but_not_of_the_number(db: Session, aziza: Panel, world: World) -> None:
    aziza.get("/leads", q=f"dilnoza {phone(1)}")
    aziza.get("/leads", q=phone(1), page=2)
    (line,) = db.scalars(select(AuditLog).where(AuditLog.action == phone_search.ACTION))
    assert (line.object_type, line.detail) == ("phone", {})
    assert line.object_id is not None
    assert not set(line.object_id.split()) & {phone(1), "0000001"}
    assert "0000001" not in line.object_id
