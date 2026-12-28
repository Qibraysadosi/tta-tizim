"""Tokens: how an admin manages them, and what they open."""

from __future__ import annotations

import hashlib
import re
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ApiToken, AuditLog, Lead, User
from app.models.enums import Role, TokenScope
from app.services import ingest
from tests.auth.helpers import bearer, error_of
from tests.auth.test_access_matrix import EXPECTED
from tests.factories import make_operator, make_user
from tests.ingest.conftest import EVENT, LEAD, NOW, Bot, Clock, MakeBot, counts

LEADS, EVENTS = TokenScope.INGEST_LEADS, TokenScope.INGEST_EVENTS


class Panel:
    """/api/tokens as one signed-in admin sees it."""

    def __init__(self, client: TestClient, admin: User) -> None:
        self.client = client
        self.headers = bearer(admin)

    def create(self, **body: Any) -> Any:
        body = {"name": "Instagram bot", "scopes": ["ingest:leads"]} | body
        return self.client.post("/api/tokens", json=body, headers=self.headers)

    def revoke(self, token_id: int) -> Any:
        return self.client.post(f"/api/tokens/{token_id}/revoke", headers=self.headers)

    def tokens(self) -> Any:
        return self.client.get("/api/tokens", headers=self.headers).json()


@pytest.fixture
def panel(client: TestClient, admin: User) -> Panel:
    return Panel(client, admin)


# --- Management -------------------------------------------------------------------------------------------


def test_new_token_is_shown_once(panel: Panel, admin: User, db: Session) -> None:
    response = panel.create(name="  Instagram bot ", scopes=["ingest:leads", "ingest:events", "ingest:leads"])
    assert response.status_code == 201
    created = response.json()
    secret = created.pop("token")
    assert re.fullmatch(r"tta_[\w-]{43}", secret)  # 32 random bytes
    assert created == {
        "id": created["id"],
        "name": "Instagram bot",
        "prefix": secret[:12],
        "scopes": ["ingest:events", "ingest:leads"],
        "created_at": created["created_at"],
        "created_by_id": admin.id,
        "last_used_at": None,
        "revoked_at": None,
    }
    assert panel.tokens() == [created]
    [row] = db.scalars(select(ApiToken))
    assert row.token_hash == hashlib.sha256(secret.encode()).hexdigest()
    assert secret not in str([getattr(row, column.key) for column in ApiToken.__table__.columns])


def test_tokens_differ(panel: Panel) -> None:
    assert len({panel.create().json()["token"] for _ in range(20)}) == 20


def test_revoked_token_stays_in_the_list(panel: Panel) -> None:
    first, second, third = (panel.create(name=name).json()["id"] for name in ("A", "B", "C"))
    revoked = panel.revoke(second)
    assert (revoked.status_code, revoked.json()["revoked_at"]) == (
        200,
        NOW.isoformat().replace("+00:00", "Z"),
    )
    assert "token" not in revoked.json()
    assert [token["id"] for token in panel.tokens()] == [third, first, second]


def test_revoking_twice_changes_nothing(panel: Panel, db: Session, clock: Clock) -> None:
    token_id = panel.create().json()["id"]
    first = panel.revoke(token_id).json()
    clock.advance(hours=1)
    assert panel.revoke(token_id).json() == first
    assert len(list(db.scalars(select(AuditLog).where(AuditLog.action == "token_revoked")))) == 1


@pytest.mark.parametrize(
    "body",
    [
        {"name": " "},
        {"name": "x" * 121},
        {"name": "a\nb"},
        {"scopes": []},
        {"scopes": ["ingest:hammasi"]},
        {"scopes": None},
    ],
)
def test_wrong_requests(panel: Panel, body: dict[str, Any]) -> None:
    assert panel.create(**body).status_code == 422
    assert panel.tokens() == []


def test_unknown_token(panel: Panel) -> None:
    assert error_of(panel.revoke(999)) == (404, "token_not_found", {})
    assert panel.revoke(0).status_code == 422


def test_audit_trail_knows_everything_but_the_token(panel: Panel, admin: User, db: Session) -> None:
    created = panel.create(name="Bot +998 00 111 22 33").json()
    panel.revoke(created["id"])
    lines = list(db.scalars(select(AuditLog).order_by(AuditLog.id)))
    assert [(line.action, line.user_id, line.ip, line.object_type, line.object_id) for line in lines] == [
        (action, admin.id, "testclient", "api_token", str(created["id"]))
        for action in ("token_created", "token_revoked")
    ]
    for line in lines:
        assert line.detail == {"name": "Bot ***", "scopes": ["ingest:leads"]}


# --- What a token opens -----------------------------------------------------------------------------------


def test_each_scope_opens_its_own_endpoint(make_bot: MakeBot) -> None:
    leads, events = make_bot(LEADS), make_bot(EVENTS)
    assert counts(leads.leads(LEAD)) == (1, 0, 0)
    assert counts(events.events(EVENT)) == (1, 0, 0)
    assert error_of(events.leads(LEAD)) == (403, "scope_missing", {"scope": "ingest:leads"})
    assert error_of(leads.events(EVENT)) == (403, "scope_missing", {"scope": "ingest:events"})


def test_revoked_token_stops_at_once(panel: Panel, client: TestClient) -> None:
    created = panel.create().json()
    bot = Bot(client, created["token"])
    assert counts(bot.leads(LEAD)) == (1, 0, 0)
    panel.revoke(created["id"])
    response = bot.leads(LEAD)
    assert error_of(response) == (401, "token_invalid", {})
    assert response.headers["www-authenticate"] == "Bearer"


def test_token_revoked_while_the_request_waits(
    panel: Panel, client: TestClient, monkeypatch: pytest.MonkeyPatch, db: Session
) -> None:
    """The token was good when the request came. Its turn comes after an import, up to 20 seconds later."""
    created = panel.create().json()
    wait = ingest._wait_for_turn

    def revoke_meanwhile() -> None:
        panel.revoke(created["id"])
        wait()

    monkeypatch.setattr(ingest, "_wait_for_turn", revoke_meanwhile)
    assert error_of(Bot(client, created["token"]).leads(LEAD)) == (401, "token_invalid", {})
    monkeypatch.undo()
    assert db.scalars(select(Lead)).all() == []
    assert counts(Bot(client, panel.create().json()["token"]).leads(LEAD)) == (1, 0, 0)  # nothing is locked


@pytest.mark.parametrize(
    "header",
    [
        None,
        "",
        "Bearer",
        "Bearer ",
        "Bearer tta_",
        "Bearer tta_noto'g'ri",
        "Bearer \xff",
        "Basic {token}",
        "{token}",
    ],
)
def test_without_a_working_token(bot: Bot, client: TestClient, header: str | None) -> None:
    token = bot.headers["Authorization"].removeprefix("Bearer ")
    headers: dict[bytes, bytes] = {}
    if header is not None:
        headers[b"Authorization"] = header.replace("{token}", token).encode("latin-1")
    for path, body in (("leads", {"leads": [LEAD]}), ("lead-events", {"events": [EVENT]})):
        response = client.post(f"/api/ingest/{path}", json=body, headers=headers)
        assert error_of(response) == (401, "token_invalid", {})


def test_almost_right_token(bot: Bot) -> None:
    right = bot.headers["Authorization"]
    for wrong in (right[:-1], right + "A", right.swapcase().replace("bEARER TTA_", "Bearer tta_")):
        bot.headers["Authorization"] = wrong
        assert error_of(bot.leads(LEAD)) == (401, "token_invalid", {})


@pytest.mark.parametrize("role", list(Role))
def test_panel_users_cannot_send(client: TestClient, db: Session, role: Role) -> None:
    user = make_user(db, role, operator_id=make_operator(db, "Lola").id)
    db.commit()
    response = client.post("/api/ingest/leads", json={"leads": [LEAD]}, headers=bearer(user))
    assert error_of(response) == (401, "token_invalid", {})


def test_token_opens_nothing_but_the_ingest_api(bot: Bot, client: TestClient) -> None:
    for (method, path), allowed in EXPECTED.items():
        if allowed == "public" or path.startswith("/api/ingest/"):
            continue
        url = re.sub(r"{[^}]+}", "1", path)
        response = client.request(method, url, headers=bot.headers)
        assert response.status_code == 401, (method, path)


def test_stranger_is_refused_before_the_records_are_checked(client: TestClient) -> None:
    response = client.post("/api/ingest/leads", json={"nima": 1})
    assert error_of(response) == (401, "token_invalid", {})


def test_last_use_is_noted_once_a_minute(bot: Bot, panel: Panel, clock: Clock) -> None:
    def last_used() -> str:
        [token] = panel.tokens()
        used: str = token["last_used_at"]
        return used

    bot.leads(LEAD)
    assert last_used() == "2026-12-22T09:00:00Z"
    clock.advance(seconds=59)
    bot.leads(LEAD)
    assert last_used() == "2026-12-22T09:00:00Z"
    clock.advance(seconds=1)
    bot.events(EVENT)
    assert last_used() == "2026-12-22T09:01:00Z"
