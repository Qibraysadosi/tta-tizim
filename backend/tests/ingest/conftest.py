"""A bot with a token of its own, the dictionaries it relies on, and a clock that stands still.

All people are invented and all phones are from the non-existent +998 00 range.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import User
from app.models.enums import Role, SourceCode, TokenScope
from tests.auth.helpers import bearer
from tests.factories import make_course, make_district, make_operator, make_source, make_user

NOW = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)

# TZ appendix D, word for word (only the text of the card is written out).
CARD = "Ism: Dilnoza Karimova\nTelefon raqami: 00 111 22 33\nYoshi: 24\ntumani: Yunusobod\nkurs: Buxgalteriya"
LEAD: dict[str, Any] = {
    "external_id": "tg:kanal:12345",
    "source": "meta_form",
    "received_at": "2026-12-22T04:15:00Z",
    "raw_text": CARD,
    "full_name": "Dilnoza Karimova",
    "phones": ["00 111 22 33"],
    "age": 24,
    "district": "Yunusobod",
    "course": "Buxgalteriya",
}
EVENT: dict[str, Any] = {
    "external_id": "tg:guruh:67890",
    "lead_external_id": "tg:kanal:12345",
    "occurred_at": "2026-12-22T04:40:00Z",
    "kind": "reaction",
    "emoji": "👍",
    "actor": "@operator_username",
    "text": None,
}
# Nothing but the required fields.
BARE = {"external_id": "sayt:1", "received_at": "2026-12-22T04:15:00Z"}

Answer = tuple[int, int, int]


class Bot:
    """A program that sends records with its token."""

    def __init__(self, client: TestClient, token: str) -> None:
        self.client = client
        self.headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    def post(self, path: str, body: Any) -> Any:
        return self.client.post(f"/api/ingest/{path}", content=json.dumps(body), headers=self.headers)

    def leads(self, *records: Any) -> Any:
        return self.post("leads", {"leads": list(records)})

    def events(self, *records: Any) -> Any:
        return self.post("lead-events", {"events": list(records)})


def counts(response: Any) -> Answer:
    """(accepted, repeated, failed) of an answer."""
    assert response.status_code == 200, response.text
    body = response.json()
    return body["accepted"], body["repeated"], body["failed"]


def problems(response: Any) -> list[tuple[int, str, str | None]]:
    """(index, code, field) of the records that were not accepted."""
    assert response.status_code == 200, response.text
    return [(error["index"], error["code"], error["field"]) for error in response.json()["errors"]]


class Clock:
    """The time as the ingest API sees it."""

    def __init__(self) -> None:
        self.now = NOW

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr("app.schemas.ingest.utc_now", clock)
    monkeypatch.setattr("app.services.api_tokens.utc_now", clock)
    return clock


@pytest.fixture(autouse=True)
def dictionaries(db: Session) -> None:
    for code in SourceCode:
        make_source(db, code)
    for course in ("Buxgalteriya", "Massaj", "Vizaj"):
        make_course(db, course)
    for district in ("Yunusobod", "Chilonzor"):
        make_district(db, district)
    make_operator(db, "Aziza", telegram_username="operator_username", telegram_id=7000000001)
    make_operator(db, "Sardor", telegram_id=7000000002)
    db.commit()


@pytest.fixture
def admin(db: Session) -> User:
    user = make_user(db, Role.ADMIN)
    db.commit()
    return user


MakeBot = Callable[..., Bot]


@pytest.fixture
def make_bot(client: TestClient, admin: User) -> MakeBot:
    """`make_bot(TokenScope.INGEST_LEADS)`: a bot whose token has only this scope; without scopes: all."""

    def make(*scopes: TokenScope) -> Bot:
        body = {"name": "Sinov bot", "scopes": list(scopes or TokenScope)}
        created = client.post("/api/tokens", json=body, headers=bearer(admin))
        return Bot(client, created.json()["token"])

    return make


@pytest.fixture
def bot(make_bot: MakeBot) -> Bot:
    return make_bot()
