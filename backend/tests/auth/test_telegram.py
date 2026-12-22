"""Signing in from the Telegram Mini App (TZ 4.16). The token and the ids are invented."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import get_settings
from app.models.enums import Role
from app.services.telegram_auth import InitDataError, sign, telegram_user_id
from tests.auth.conftest import AddUser, Clock, Trail
from tests.auth.helpers import error_of

BOT_TOKEN = "1000000001:synthetic-token-for-tests-only"
TELEGRAM_ID = 7_000_000_123_456  # wider than 32 bits on purpose
NOW = datetime(2026, 12, 22, 5, 0, tzinfo=UTC)
DAY = timedelta(days=1)


def init_data(*, token: str = BOT_TOKEN, at: datetime = NOW, user: Any = None, **changes: str) -> str:
    """What `Telegram.WebApp.initData` holds; `changes` are applied after signing."""
    fields = {
        "auth_date": str(int(at.timestamp())),
        "query_id": "AAF-sinov",
        "signature": "third-party-signature",
        "user": json.dumps(user or {"id": TELEGRAM_ID, "first_name": "Sinov & Ko'k"}, ensure_ascii=False),
    }
    return urlencode({**fields, "hash": sign(fields, token), **changes})


@pytest.fixture
def bot(monkeypatch: pytest.MonkeyPatch, clock: Clock) -> Clock:
    """A panel with a configured bot; the clock stands at NOW."""
    monkeypatch.setattr(get_settings(), "telegram_bot_token", SecretStr(BOT_TOKEN))
    assert clock.now == NOW
    return clock


def _sign_in(client: TestClient, data: str) -> Any:
    return client.post("/api/auth/telegram", json={"init_data": data})


def test_known_example_is_signed_as_telegram_does() -> None:
    """Independent of our own helper: the digest was computed with openssl from the documented recipe."""
    fields = {"auth_date": "1700000000", "query_id": "Q", "user": '{"id":42}'}
    assert sign(fields, "42:TEST") == "0581346c788dcc8e38d691f8196cff0e7eb5a354bdacce449bcb4ee44649dddb"


def test_linked_user_gets_a_session_without_a_cookie(
    client: TestClient, add_user: AddUser, trail: Trail, bot: Clock
) -> None:
    user = add_user(Role.RAHBAR, "malika", telegram_id=TELEGRAM_ID, password=None)
    response = _sign_in(client, init_data())
    assert response.status_code == 200
    assert response.json()["user"]["id"] == user.id
    assert "set-cookie" not in response.headers
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=headers).json()["login"] == "malika"
    assert [(line.user_id, line.detail) for line in trail("login")] == [(user.id, {"via": "telegram"})]


def test_unknown_telegram_user_learns_the_id_to_be_linked(client: TestClient, bot: Clock) -> None:
    assert error_of(_sign_in(client, init_data())) == (
        403,
        "telegram_not_linked",
        {"telegram_id": TELEGRAM_ID},
    )


def test_deactivated_user_is_treated_as_unknown(client: TestClient, add_user: AddUser, bot: Clock) -> None:
    add_user(telegram_id=TELEGRAM_ID, is_active=False)
    assert error_of(_sign_in(client, init_data()))[:2] == (403, "telegram_not_linked")


@pytest.mark.parametrize("token", [None, SecretStr("")])
def test_without_a_bot_token_the_mode_is_off(
    client: TestClient, add_user: AddUser, monkeypatch: pytest.MonkeyPatch, token: SecretStr | None
) -> None:
    """Data signed with an empty key must not open the account of a linked user."""
    monkeypatch.setattr(get_settings(), "telegram_bot_token", token)
    add_user(telegram_id=TELEGRAM_ID)
    forged = init_data(token="", at=datetime.now(UTC))
    assert error_of(_sign_in(client, forged)) == (503, "telegram_not_configured", {})


@pytest.mark.parametrize(
    "data",
    [
        init_data(token="1000000001:another-token"),
        init_data(user=None, auth_date=str(int(NOW.timestamp()) + 1)),
        init_data(extra="1"),
        init_data(hash=""),
        init_data(hash="ў"),
        init_data(user={"first_name": "no id"}),
        init_data(user={"id": "7000000001"}),
        init_data(user={"id": True}),
        init_data(user=["not", "an", "object"]),
        "",
        "hash",
        "%%%",
    ],
)
def test_forged_or_damaged_data_is_refused(data: str) -> None:
    with pytest.raises(InitDataError) as error:
        telegram_user_id(data, BOT_TOKEN, now=NOW, max_age=DAY)
    assert error.value.code == "telegram_data_invalid"


@pytest.mark.parametrize(
    ("age", "is_accepted"),
    [
        (timedelta(0), True),
        (DAY, True),
        (DAY + timedelta(seconds=1), False),
        (-timedelta(minutes=5), True),  # the phone's clock is a little fast
        (-timedelta(minutes=6), False),
    ],
)
def test_age_limit(age: timedelta, is_accepted: bool) -> None:
    data = init_data(at=NOW - age)
    if is_accepted:
        assert telegram_user_id(data, BOT_TOKEN, now=NOW, max_age=DAY) == TELEGRAM_ID
        return
    with pytest.raises(InitDataError) as error:
        telegram_user_id(data, BOT_TOKEN, now=NOW, max_age=DAY)
    assert error.value.code == "telegram_data_expired"


def test_forgeries_are_throttled_but_an_old_copy_is_not_an_attack(
    client: TestClient, trail: Trail, bot: Clock
) -> None:
    for _ in range(8):
        assert error_of(_sign_in(client, init_data(at=NOW - 2 * DAY)))[:2] == (401, "telegram_data_expired")
    assert trail("login_failed") == []
    for _ in range(get_settings().login_max_attempts):
        assert error_of(_sign_in(client, init_data(hash="0")))[:2] == (401, "telegram_data_invalid")
    assert error_of(_sign_in(client, init_data()))[:2] == (429, "too_many_attempts")
