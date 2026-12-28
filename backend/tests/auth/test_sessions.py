"""Life of a session: access token, renewal by cookie, password change, signing out."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import get_settings
from app.core.security import TokenClaims, TokenKind, create_token, read_token
from app.models import User
from app.models.enums import Role
from tests.auth.conftest import AddUser, Clock, Trail
from tests.auth.helpers import PASSWORD, bearer, error_of, sign_in

COOKIE = "tta_refresh"
NOT_AUTHENTICATED: tuple[int, str, dict[str, Any]] = (401, "not_authenticated", {})
NEW_PASSWORD = "yangi-parol-27"


def use_cookie(client: TestClient, token: str) -> None:
    client.cookies.clear()
    client.cookies.set(COOKIE, token)


@contextmanager
def tokens_issued_ago(monkeypatch: pytest.MonkeyPatch, **delta: float) -> Iterator[None]:
    with monkeypatch.context() as patch:
        patch.setattr(security, "utc_now", lambda: datetime.now(UTC) - timedelta(**delta))
        yield


def change_password(client: TestClient, user: User, current: str = PASSWORD, new: str = NEW_PASSWORD) -> Any:
    body = {"current_password": current, "new_password": new}
    return client.post("/api/auth/password", json=body, headers=bearer(user))


# --- Access token -------------------------------------------------------------------------------------


def test_me(client: TestClient, add_user: AddUser) -> None:
    admin = add_user(Role.ADMIN, full_name="Aziza Sinova")
    token = sign_in(client, "aziza").json()["access_token"]
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json() == {
        "id": admin.id,
        "full_name": "Aziza Sinova",
        "login": "aziza",
        "role": "admin",
        "operator_id": None,
        "permissions": [
            "overview:view",
            "own:view",
            "all:view",
            "phones:view",
            "export",
            "import",
            "settings:manage",
            "users:manage",
            "tokens:manage",
        ],
    }


def test_access_token_is_required(client: TestClient, add_user: AddUser) -> None:
    user = add_user()
    valid = create_token(TokenKind.ACCESS, user.id, 0)
    refused = [
        {},
        {"Authorization": ""},
        {"Authorization": "Bearer"},
        {"Authorization": valid},
        {"Authorization": f"Basic {valid}"},
        {"Authorization": f"Bearer {valid}x"},
        {"Authorization": f"Bearer {create_token(TokenKind.REFRESH, user.id, 0)}"},
        {"Authorization": f"Bearer {create_token(TokenKind.ACCESS, user.id, 1)}"},
        {"Authorization": f"Bearer {create_token(TokenKind.ACCESS, user.id + 1, 0)}"},
    ]
    for headers in refused:
        response = client.get("/api/auth/me", headers=headers)
        assert error_of(response) == NOT_AUTHENTICATED, headers
        assert response.headers["www-authenticate"] == "Bearer"
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {valid}"}).status_code == 200


def test_cookie_alone_does_not_open_the_api(client: TestClient, add_user: AddUser) -> None:
    """Otherwise a forged link or form could act in the user's name."""
    user = add_user()
    use_cookie(client, create_token(TokenKind.REFRESH, user.id, 0))
    assert error_of(client.get("/api/auth/me")) == NOT_AUTHENTICATED


def test_role_and_status_come_from_the_database(client: TestClient, db: Session, add_user: AddUser) -> None:
    user = add_user(Role.ADMIN)
    headers = bearer(user)
    user.role = Role.RAHBAR
    db.commit()
    assert client.get("/api/auth/me", headers=headers).json()["role"] == "rahbar"
    assert client.get("/api/users", headers=headers).status_code == 403
    user.is_active = False
    db.commit()
    assert error_of(client.get("/api/auth/me", headers=headers)) == NOT_AUTHENTICATED


# --- Renewal ------------------------------------------------------------------------------------------


def test_refresh_rotates_the_cookie(
    client: TestClient, add_user: AddUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = add_user(Role.RAHBAR)
    with tokens_issued_ago(monkeypatch, days=1):
        first = sign_in(client, "aziza")

    before = client.cookies[COOKIE]
    response = client.post("/api/auth/refresh")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"access_token", "expires_in", "user"}
    assert body["access_token"] != first.json()["access_token"]
    assert body["user"] == first.json()["user"]
    assert body["expires_in"] == 1800
    assert read_token(body["access_token"], TokenKind.ACCESS) == TokenClaims(user.id, 0)

    after = client.cookies[COOKIE]
    assert after != before
    assert read_token(after, TokenKind.REFRESH) == TokenClaims(user.id, 0)
    assert "Max-Age=2592000" in response.headers["set-cookie"]


def test_refresh_is_refused(
    client: TestClient, db: Session, add_user: AddUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = add_user()
    assert error_of(client.post("/api/auth/refresh")) == NOT_AUTHENTICATED

    valid = create_token(TokenKind.REFRESH, user.id, 0)
    with tokens_issued_ago(monkeypatch, days=30, minutes=1):
        expired = create_token(TokenKind.REFRESH, user.id, 0)
    for token in (expired, "buzuq", create_token(TokenKind.ACCESS, user.id, 0)):
        use_cookie(client, token)
        response = client.post("/api/auth/refresh")
        assert error_of(response) == NOT_AUTHENTICATED
        assert "set-cookie" not in response.headers

    use_cookie(client, valid)
    assert client.post("/api/auth/refresh").status_code == 200
    user.token_version = 1
    db.commit()
    use_cookie(client, valid)
    assert error_of(client.post("/api/auth/refresh")) == NOT_AUTHENTICATED
    user.token_version = 0
    user.is_active = False
    db.commit()
    assert error_of(client.post("/api/auth/refresh")) == NOT_AUTHENTICATED


# --- Signing out --------------------------------------------------------------------------------------


def test_logout(client: TestClient, add_user: AddUser, trail: Trail) -> None:
    user = add_user()
    sign_in(client, "aziza")
    response = client.post("/api/auth/logout")
    assert (response.status_code, response.content) == (204, b"")
    cookie = response.headers["set-cookie"]
    assert cookie.startswith('tta_refresh="";')
    assert {"HttpOnly", "Max-Age=0", "Path=/api/auth", "SameSite=strict"} <= set(cookie.split("; "))
    assert COOKIE not in client.cookies
    assert [(line.action, line.user_id) for line in trail()] == [("login", user.id), ("logout", user.id)]

    assert error_of(client.post("/api/auth/refresh")) == NOT_AUTHENTICATED
    assert client.post("/api/auth/logout").status_code == 204  # nothing left to end, still fine
    assert len(trail()) == 2


def test_logout_everywhere(client: TestClient, db: Session, add_user: AddUser, trail: Trail) -> None:
    """Unlike the ordinary one, it also ends sessions of which somebody else holds the cookie or the token."""
    user, other = add_user(), add_user(login="bekzod")
    headers = {"Authorization": f"Bearer {sign_in(client, 'aziza').json()['access_token']}"}
    stolen = client.cookies[COOKIE]
    client.post("/api/auth/logout")
    use_cookie(client, stolen)
    assert client.post("/api/auth/refresh").status_code == 200

    response = client.post("/api/auth/logout-everywhere", headers=headers)
    assert (response.status_code, response.content) == (204, b"")
    assert response.headers["set-cookie"].startswith('tta_refresh="";')
    assert error_of(client.get("/api/auth/me", headers=headers)) == NOT_AUTHENTICATED
    use_cookie(client, stolen)
    assert error_of(client.post("/api/auth/refresh")) == NOT_AUTHENTICATED

    assert [(line.action, line.user_id) for line in trail()] == [
        ("login", user.id),
        ("logout", user.id),
        ("logout_everywhere", user.id),
    ]
    assert client.get("/api/auth/me", headers=bearer(other)).status_code == 200
    assert sign_in(client, "aziza").status_code == 200


def test_logout_everywhere_needs_a_session(
    client: TestClient, db: Session, add_user: AddUser, trail: Trail
) -> None:
    """The cookie is not enough: a forged form could otherwise sign people out."""
    user = add_user()
    use_cookie(client, create_token(TokenKind.REFRESH, user.id, 0))
    assert error_of(client.post("/api/auth/logout-everywhere")) == NOT_AUTHENTICATED
    db.refresh(user)
    assert (user.token_version, trail()) == (0, [])


# --- Password -----------------------------------------------------------------------------------------


def test_password_change(client: TestClient, db: Session, add_user: AddUser, trail: Trail) -> None:
    user = add_user()
    phone = create_token(TokenKind.REFRESH, user.id, 0)
    old_headers = bearer(user)
    sign_in(client, "aziza")

    response = change_password(client, user)
    assert (response.status_code, response.content) == (204, b"")
    db.refresh(user)
    assert user.token_version == 1

    # This browser goes on with its new cookie; the old access token and all other devices are out.
    assert error_of(client.get("/api/auth/me", headers=old_headers)) == NOT_AUTHENTICATED
    renewed = client.post("/api/auth/refresh").json()["access_token"]
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {renewed}"}).status_code == 200
    use_cookie(client, phone)
    assert error_of(client.post("/api/auth/refresh")) == NOT_AUTHENTICATED

    assert sign_in(client, "aziza").status_code == 401
    assert sign_in(client, "aziza", NEW_PASSWORD).status_code == 200
    [line] = trail("password_changed")
    assert (line.user_id, line.object_type, line.object_id, line.detail) == (
        user.id,
        "user",
        str(user.id),
        {},
    )


@pytest.mark.parametrize(
    ("new", "expected"),
    [
        ("7-belgi", (400, "password_too_short", {"min_length": 8})),
        ("", (400, "password_too_short", {"min_length": 8})),
        ("aziza.sinova", (400, "password_equals_login", {})),
        ("Aziza.Sinova", (400, "password_equals_login", {})),
        ("Aziza.Sinova1!", (400, "password_too_simple", {})),  # contains the login
        ("12345678", (400, "password_too_simple", {})),
        ("+998 00 123-45-67", (400, "password_too_simple", {})),
        ("01.02.1999", (400, "password_too_simple", {})),
        ("aaaaaaaa", (400, "password_too_simple", {})),
        ("Qwerty123", (400, "password_too_simple", {})),
        ("PAROL-2026!", (400, "password_too_simple", {})),
    ],
)
def test_password_policy(
    client: TestClient, db: Session, add_user: AddUser, new: str, expected: tuple[int, str, dict[str, int]]
) -> None:
    user = add_user(login="aziza.sinova")
    response = change_password(client, user, new=new)
    assert error_of(response) == expected
    assert "set-cookie" not in response.headers
    db.refresh(user)
    assert user.token_version == 0
    assert sign_in(client, "aziza.sinova").status_code == 200


@pytest.mark.parametrize("new", ["8-belgi!", "parol-bahor-gul", "k7mw-3xqd-9fzt-hc2v", "олма-анор-7"])
def test_password_that_is_good_enough(client: TestClient, add_user: AddUser, new: str) -> None:
    assert change_password(client, add_user(), new=new).status_code == 204


def test_wrong_current_password_counts_as_a_failed_sign_in(
    client: TestClient, add_user: AddUser, trail: Trail, clock: Clock
) -> None:
    """A phone left unlocked must not allow endless guessing."""
    user = add_user()
    for _ in range(get_settings().login_max_attempts):
        assert error_of(change_password(client, user, current="xato")) == (400, "wrong_password", {})
    assert [line.user_id for line in trail("login_failed")] == [user.id] * 5
    blocked = (429, "too_many_attempts", {"retry_after_seconds": 900})
    assert error_of(change_password(client, user)) == blocked
    assert error_of(sign_in(client, "aziza")) == blocked
