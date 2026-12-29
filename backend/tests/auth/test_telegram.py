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
from app.services import users
from app.services.telegram_auth import InitDataError, sign, telegram_user_id
from app.services.users import MINI_APP
from tests.auth.conftest import AddUser, Clock, Trail
from tests.auth.helpers import bearer, error_of, sign_in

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


def _sign_in(client: TestClient, data: str, headers: dict[str, str] | None = None) -> Any:
    return client.post("/api/auth/telegram", json={"init_data": data}, headers=headers)


def test_known_example_is_signed_as_telegram_does() -> None:
    """Independent of our own helper: the digest was computed with openssl from the documented recipe."""
    fields = {"auth_date": "1700000000", "query_id": "Q", "user": '{"id":42}'}
    assert sign(fields, "42:TEST") == "0581346c788dcc8e38d691f8196cff0e7eb5a354bdacce449bcb4ee44649dddb"
    # Apps since Bot API 8.0 send a `signature` too; only `hash` itself is left out of what is signed.
    fields["signature"] = "S"
    assert sign(fields, "42:TEST") == "c11bf2698fd17efd393d3f0faf2fcc13b8fe0f7768f78e08b09206eb71023c9d"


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


def test_an_open_mini_app_leaves_one_line_however_long_it_stays_open(
    client: TestClient, add_user: AddUser, trail: Trail, bot: Clock
) -> None:
    """Its access token expires every half hour, and it signs in again with the same data."""
    user = add_user(Role.RAHBAR, telegram_id=TELEGRAM_ID)
    data = init_data()
    token = _sign_in(client, data).json()["access_token"]
    for _ in range(3):
        bot.advance(minutes=31)
        answer = _sign_in(client, data, {"Authorization": f"Bearer {token}"})
        token = answer.json()["access_token"]
    assert [line.user_id for line in trail()] == [user.id]
    assert user.last_login_at == NOW

    # The data alone may have been copied, and somebody else's token proves nothing.
    stranger = add_user(login="bekzod")
    for headers in (None, bearer(stranger), {"Authorization": token}, {"Authorization": "Bearer x"}):
        assert _sign_in(client, data, headers).status_code == 200
    assert [line.action for line in trail()] == ["login"] * 5


def test_signing_out_everywhere_shows_who_comes_back(
    client: TestClient, add_user: AddUser, trail: Trail, bot: Clock
) -> None:
    add_user(telegram_id=TELEGRAM_ID)
    data = init_data()
    headers = {"Authorization": f"Bearer {_sign_in(client, data).json()['access_token']}"}
    assert client.post("/api/auth/logout-everywhere", headers=headers).status_code == 204
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    assert _sign_in(client, data, headers).status_code == 200
    assert [line.action for line in trail()] == ["login", "logout_everywhere", "login"]


def test_signing_out_of_the_mini_app_is_recorded(
    client: TestClient, add_user: AddUser, trail: Trail, bot: Clock
) -> None:
    """There is no cookie to tell who leaves. One that is there belongs to somebody else at this phone."""
    user, other = add_user(telegram_id=TELEGRAM_ID), add_user(login="bekzod")
    headers = {"Authorization": f"Bearer {_sign_in(client, init_data()).json()['access_token']}"}
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert [line.user_id for line in trail("logout")] == [user.id]

    sign_in(client, other.login)
    client.post("/api/auth/logout", headers=headers)
    assert [line.user_id for line in trail("logout")] == [user.id, user.id]
    assert client.cookies == {}


def test_unknown_telegram_user_learns_the_id_to_be_linked(client: TestClient, bot: Clock) -> None:
    assert error_of(_sign_in(client, init_data())) == (
        403,
        "telegram_not_linked",
        {"telegram_id": TELEGRAM_ID},
    )


def test_deactivated_user_is_treated_as_unknown(client: TestClient, add_user: AddUser, bot: Clock) -> None:
    add_user(telegram_id=TELEGRAM_ID, is_active=False)
    assert error_of(_sign_in(client, init_data()))[:2] == (403, "telegram_not_linked")


def test_forgeries_from_many_addresses_do_not_fill_the_trail(
    client: TestClient, trail: Trail, bot: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "trusted_proxy_count", 1)
    monkeypatch.setattr(users, "MAX_FORGERIES", 3)
    for _ in range(2):  # the next window has room again
        for number in range(5):
            answer = _sign_in(client, init_data(hash="0"), {"X-Forwarded-For": f"203.0.113.{number}"})
            assert error_of(answer)[:2] == (401, "telegram_data_invalid")
        bot.advance(minutes=16)
    assert [line.ip for line in trail("login_failed")] == [f"203.0.113.{number}" for number in range(3)] * 2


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
    client: TestClient, add_user: AddUser, trail: Trail, bot: Clock
) -> None:
    add_user(telegram_id=TELEGRAM_ID)
    for _ in range(8):
        assert error_of(_sign_in(client, init_data(at=NOW - 2 * DAY)))[:2] == (401, "telegram_data_expired")
    assert trail("login_failed") == []
    for _ in range(get_settings().login_max_attempts):
        assert error_of(_sign_in(client, init_data(hash="0")))[:2] == (401, "telegram_data_invalid")
    assert error_of(_sign_in(client, init_data(hash="0")))[:2] == (429, "too_many_attempts")
    # Colleagues share the address of the office with whoever has sent these.
    assert _sign_in(client, init_data()).status_code == 200


def test_after_the_bot_got_a_new_token_the_panel_opens_at_once(
    client: TestClient, add_user: AddUser, bot: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """docs/ORNATISH.md, a stolen token: panels that are still open in the office have data of the old one."""
    add_user(telegram_id=TELEGRAM_ID)
    old, new = init_data(), "1000000001:another-synthetic-token"
    monkeypatch.setattr(get_settings(), "telegram_bot_token", SecretStr(new))
    for _ in range(get_settings().login_max_attempts):
        assert error_of(_sign_in(client, old))[:2] == (401, "telegram_data_invalid")
    assert _sign_in(client, init_data(token=new)).status_code == 200


def test_forgeries_from_many_addresses_shut_nobody_out(
    client: TestClient, add_user: AddUser, bot: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """All Mini App users are counted together, so failures elsewhere say nothing about one of them."""
    monkeypatch.setattr(get_settings(), "trusted_proxy_count", 1)
    add_user(telegram_id=TELEGRAM_ID)
    for number in range(60):
        address = {"X-Forwarded-For": f"203.0.113.{number}"}
        assert _sign_in(client, init_data(hash="0"), address).status_code == 401
    assert _sign_in(client, init_data(), {"X-Forwarded-For": "192.0.2.1"}).status_code == 200


@pytest.mark.parametrize("login", ["telegram", MINI_APP])
def test_no_password_guess_counts_as_a_forgery(
    client: TestClient, add_user: AddUser, bot: Clock, login: str
) -> None:
    add_user(telegram_id=TELEGRAM_ID)
    for _ in range(get_settings().login_max_attempts):
        assert sign_in(client, login, "xato-parol").status_code == 401
    assert sign_in(client, login).status_code == 429
    assert _sign_in(client, init_data()).status_code == 200
