"""POST /api/auth/login: who gets in, what the browser receives, how guessing is slowed down."""

from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core import security
from app.core.config import get_settings
from app.core.security import TokenClaims, TokenKind, read_token
from app.db.base import Base
from app.db.session import build_engine, get_sessionmaker
from app.main import create_app
from app.models import User
from app.models.enums import Role
from tests.auth.conftest import AddUser, Clock, Trail
from tests.auth.helpers import PASSWORD, bearer, error_of, sign_in

LIMIT = 5  # settings.login_max_attempts
WINDOW = 15  # settings.login_window_minutes


def test_success(client: TestClient, db: Session, add_user: AddUser, trail: Trail, clock: Clock) -> None:
    user = add_user(Role.OPERATOR, "aziza", full_name="Aziza Sinova")
    response = sign_in(client, "aziza")
    assert response.status_code == 200
    body = response.json()
    assert read_token(body.pop("access_token"), TokenKind.ACCESS) == TokenClaims(user.id, 0)
    assert body == {
        "expires_in": 30 * 60,
        "user": {
            "id": user.id,
            "full_name": "Aziza Sinova",
            "login": "aziza",
            "role": "operator",
            "operator_id": user.operator_id,
            "permissions": ["overview:view", "own:view"],
        },
    }

    db.refresh(user)
    assert user.last_login_at == clock.now
    [line] = trail()
    assert (line.action, line.user_id, line.ip, line.at) == ("login", user.id, "testclient", clock.now)


@pytest.mark.parametrize("secure", [True, False])
def test_refresh_cookie(
    client: TestClient, add_user: AddUser, monkeypatch: pytest.MonkeyPatch, secure: bool
) -> None:
    monkeypatch.setattr(get_settings(), "cookie_secure", secure)
    user = add_user()
    value, *attributes = sign_in(client, "aziza").headers["set-cookie"].split("; ")
    name, _, token = value.partition("=")
    assert name == "tta_refresh"
    assert read_token(token, TokenKind.REFRESH) == TokenClaims(user.id, 0)
    expected = {"HttpOnly", "Max-Age=2592000", "Path=/api/auth", "SameSite=strict"}
    assert set(attributes) == (expected | {"Secure"} if secure else expected)


@pytest.mark.parametrize("typed", ["Aziza", " aziza ", "AZIZA\t"])
def test_login_ignores_case_and_outer_spaces(client: TestClient, add_user: AddUser, typed: str) -> None:
    add_user(login="aziza")
    assert sign_in(client, typed).status_code == 200


def test_password_is_taken_literally(client: TestClient, add_user: AddUser) -> None:
    add_user(password=" Ikki bo'shliq ")
    assert sign_in(client, "aziza", "Ikki bo'shliq").status_code == 401
    assert sign_in(client, "aziza", " ikki bo'shliq ").status_code == 401
    assert sign_in(client, "aziza", " Ikki bo'shliq ").status_code == 200


def test_every_refusal_looks_the_same(client: TestClient, add_user: AddUser, trail: Trail) -> None:
    known = add_user(login="aziza")
    inactive = add_user(login="bekzod", is_active=False)
    telegram_only = add_user(login="dilshod", password=None, telegram_id=1001)

    answers = [
        sign_in(client, "nomalum"),
        sign_in(client, "aziza", "xato-parol"),
        sign_in(client, "aziza", ""),
        sign_in(client, "bekzod"),
        sign_in(client, "dilshod"),
        sign_in(client, "Кириллча логин"),
    ]
    assert {(a.status_code, a.text) for a in answers} == {
        (401, '{"detail":{"code":"login_failed","params":{}}}')
    }
    assert all("set-cookie" not in a.headers for a in answers)
    lines = trail()
    assert {line.action for line in lines} == {"login_failed"}
    assert [line.user_id for line in lines] == [None, known.id, known.id, inactive.id, telegram_only.id, None]


def test_trail_does_not_repeat_what_was_typed(client: TestClient, add_user: AddUser, trail: Trail) -> None:
    """People do type a password or a phone number into the login field."""
    add_user(login="aziza")
    sign_in(client, PASSWORD, "aziza")
    sign_in(client, "+998001234567", PASSWORD)
    sign_in(client, "aziza")
    for line in trail():
        written = f"{line.object_type} {line.object_id} {line.detail}"
        assert PASSWORD not in written
        assert "1234567" not in written


def test_old_hashes_are_renewed(client: TestClient, db: Session, add_user: AddUser) -> None:
    old = PasswordHasher(time_cost=2, memory_cost=8, parallelism=1).hash(PASSWORD)
    user = add_user(password_hash=old)
    assert sign_in(client, "aziza").status_code == 200
    db.refresh(user)
    renewed = user.password_hash
    assert renewed is not None
    assert renewed.startswith("$argon2id$v=19$m=8,t=1,p=1$")
    assert user.token_version == 0  # other devices stay signed in

    assert sign_in(client, "aziza").status_code == 200
    db.refresh(user)
    assert user.password_hash == renewed


@pytest.mark.parametrize(
    "body",
    [
        "{}",
        '{"login": "aziza"}',
        '{"login": "azi\\u0000za", "password": "x"}',  # PostgreSQL has no NUL in texts
        '{"login": "aziza", "password": null}',
        '{"login": ["aziza"], "password": "x"}',
        '{"login": NaN, "password": "x"}',  # these two cannot be repeated in a JSON answer
        '{"login": "\\ud800", "password": "x"}',
        "[]",
        "{",
    ],
)
def test_malformed_bodies(client: TestClient, trail: Trail, body: str) -> None:
    response = client.post("/api/auth/login", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    for problem in response.json()["detail"]:
        assert set(problem) == {"type", "loc", "msg", "ctx"}
        assert all(type(limit) in (int, float) for limit in problem["ctx"].values())
    assert trail() == []


def test_answer_does_not_repeat_the_password(client: TestClient) -> None:
    response = sign_in(client, "aziza", "maxfiy" + "x" * 200)
    assert response.json()["detail"][0]["loc"] == ["body", "password"]
    assert "maxfiy" not in response.text


def test_overlong_input(client: TestClient) -> None:
    assert sign_in(client, "a" * 64, "x" * 200).status_code == 401
    assert sign_in(client, "a" * 65).status_code == 422
    assert sign_in(client, "aziza", "x" * 201).status_code == 422


# --- Limits on attempts -------------------------------------------------------------------------------


def fail(client: TestClient, login: str = "aziza", times: int = 1, **headers: str) -> None:
    for _ in range(times):
        assert error_of(sign_in(client, login, "xato-parol", **headers)) == (401, "login_failed", {})


def assert_blocked(client: TestClient, login: str, seconds: int, **headers: str) -> None:
    """Even the right password is refused, with the waiting time in the body and in the header."""
    response = sign_in(client, login, **headers)
    assert error_of(response) == (429, "too_many_attempts", {"retry_after_seconds": seconds})
    assert response.headers["retry-after"] == str(seconds)


def test_blocked_after_too_many_failures(
    client: TestClient, add_user: AddUser, trail: Trail, clock: Clock
) -> None:
    add_user(login="aziza")
    for _ in range(LIMIT):
        fail(client)
        clock.advance(minutes=1)
    # The first failure was 5 minutes ago and leaves the window of 15 minutes in 10.
    assert_blocked(client, "aziza", 10 * 60)
    clock.advance(minutes=9, seconds=59.5)
    assert_blocked(client, "aziza", 1)
    assert len(trail("login_failed")) == LIMIT  # refused attempts do not prolong the wait

    clock.advance(seconds=0.5)
    fail(client)  # one attempt fits again, and it was wrong
    assert_blocked(client, "aziza", 60)
    clock.advance(minutes=1)
    assert sign_in(client, "aziza").status_code == 200


def test_unknown_logins_are_blocked_too(client: TestClient, clock: Clock) -> None:
    """Otherwise the answer would tell which logins exist."""
    fail(client, "nomalum", LIMIT)
    assert_blocked(client, "nomalum", WINDOW * 60)


def test_other_logins_are_not_affected(client: TestClient, add_user: AddUser, clock: Clock) -> None:
    add_user(login="aziza")
    add_user(login="bekzod")
    fail(client, "aziza", LIMIT)
    assert_blocked(client, "aziza", WINDOW * 60)
    assert sign_in(client, "bekzod").status_code == 200
    assert_blocked(client, "aziza", WINDOW * 60)  # somebody else's success changes nothing


def test_success_resets_the_counter(client: TestClient, add_user: AddUser, clock: Clock) -> None:
    add_user(login="aziza")
    fail(client, times=LIMIT - 1)
    assert sign_in(client, "aziza").status_code == 200
    fail(client, times=LIMIT - 1)
    assert sign_in(client, "aziza").status_code == 200
    fail(client, times=LIMIT)
    assert_blocked(client, "aziza", WINDOW * 60)


def test_addresses_are_counted_separately(
    client: TestClient, add_user: AddUser, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "trusted_proxy_count", 1)
    add_user(login="aziza")
    fail(client, times=LIMIT, x_forwarded_for="203.0.113.7")
    assert_blocked(client, "aziza", WINDOW * 60, x_forwarded_for="203.0.113.7")
    # The owner signs in from another place; that must not give the guesser new attempts.
    assert sign_in(client, "aziza", x_forwarded_for="203.0.113.8").status_code == 200
    assert_blocked(client, "aziza", WINDOW * 60, x_forwarded_for="203.0.113.7")
    # Inventing a longer header does not help either: only the proxy's own entry counts.
    assert_blocked(client, "aziza", WINDOW * 60, x_forwarded_for="203.0.113.9, 203.0.113.7")


def test_one_address_trying_many_logins(
    client: TestClient, add_user: AddUser, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "trusted_proxy_count", 1)
    add_user(login="aziza")
    for number in range(LIMIT * 5 - 1):
        fail(client, f"login{number}", x_forwarded_for="203.0.113.7")
    assert sign_in(client, "aziza", x_forwarded_for="203.0.113.7").status_code == 200
    clock.advance(minutes=5)
    fail(client, "login", x_forwarded_for="203.0.113.7")
    # A success does not clear the wider counter: an insider could use it to guess for ever.
    assert_blocked(client, "aziza", 10 * 60, x_forwarded_for="203.0.113.7")
    assert sign_in(client, "aziza", x_forwarded_for="203.0.113.8").status_code == 200


def test_one_login_from_many_addresses(
    client: TestClient, add_user: AddUser, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Whoever takes a new address for every guess is stopped as well, but nobody can lock the owner out."""
    monkeypatch.setattr(get_settings(), "trusted_proxy_count", 1)
    add_user(login="aziza")
    add_user(login="bekzod")
    office, elsewhere = "198.51.100.7", "192.0.2.1"
    assert sign_in(client, "aziza", x_forwarded_for=office).status_code == 200
    for number in range(LIMIT * 10 - 1):
        fail(client, x_forwarded_for=f"203.0.113.{number}")
    clock.advance(minutes=5)
    fail(client, x_forwarded_for=elsewhere)
    assert_blocked(client, "aziza", 10 * 60, x_forwarded_for=elsewhere)
    assert_blocked(client, "aziza", 10 * 60, x_forwarded_for="192.0.2.2")
    assert sign_in(client, "bekzod", x_forwarded_for=elsewhere).status_code == 200
    # The owner gets in from the usual address. The guesser gains nothing by that.
    assert sign_in(client, "aziza", x_forwarded_for=office).status_code == 200
    assert_blocked(client, "aziza", 10 * 60, x_forwarded_for=elsewhere)
    clock.advance(minutes=10)
    assert sign_in(client, "aziza", x_forwarded_for=elsewhere).status_code == 200


def test_unknown_login_from_many_addresses(
    client: TestClient, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same answers as for a real one, otherwise they would tell which logins exist."""
    monkeypatch.setattr(get_settings(), "trusted_proxy_count", 1)
    for number in range(LIMIT * 10):
        fail(client, "nomalum", x_forwarded_for=f"203.0.113.{number}")
    assert_blocked(client, "nomalum", WINDOW * 60, x_forwarded_for="192.0.2.1")


@pytest.mark.parametrize(("days", "is_known"), [(89, True), (90, False)])
def test_how_long_an_address_stays_known(
    client: TestClient,
    add_user: AddUser,
    clock: Clock,
    monkeypatch: pytest.MonkeyPatch,
    days: int,
    is_known: bool,
) -> None:
    monkeypatch.setattr(get_settings(), "trusted_proxy_count", 1)
    add_user(login="aziza")
    assert sign_in(client, "aziza", x_forwarded_for="198.51.100.7").status_code == 200
    clock.advance(days=days)
    for number in range(LIMIT * 10):
        fail(client, x_forwarded_for=f"203.0.113.{number}")
    answer = sign_in(client, "aziza", x_forwarded_for="198.51.100.7").status_code
    assert answer == (200 if is_known else 429)


def test_ipv6_network_counts_as_one_address(
    client: TestClient, add_user: AddUser, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every connection has 2**64 addresses to choose from."""
    monkeypatch.setattr(get_settings(), "trusted_proxy_count", 1)
    add_user(login="aziza")
    for number in range(LIMIT):
        fail(client, x_forwarded_for=f"2001:db8:0:7:{number:x}::1")
    assert_blocked(client, "aziza", WINDOW * 60, x_forwarded_for="2001:db8:0:7:ffff::1")
    assert sign_in(client, "aziza", x_forwarded_for="2001:db8:0:8::1").status_code == 200


@pytest.mark.parametrize(
    ("path", "body", "refusal"),
    [
        ("login", {"login": "aziza", "password": "xato"}, 401),
        ("password", {"current_password": "xato", "new_password": "ogri-parol-1"}, 400),
    ],
)
def test_parallel_guesses_do_not_slip_past_the_limit(
    tmp_path: Path, path: str, body: dict[str, str], refusal: int
) -> None:
    """Needs a database with one connection per session, unlike the shared in-memory one."""
    engine = build_engine(f"sqlite:///{tmp_path / 'parallel.sqlite3'}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine, expire_on_commit=False)
    user = User(
        role=Role.ADMIN, login="aziza", full_name="Aziza", password_hash=security.hash_password(PASSWORD)
    )
    with sessions.begin() as db:
        db.add(user)
    app = create_app()
    app.dependency_overrides[get_sessionmaker] = lambda: sessions

    def guess(_number: int) -> int:
        return client.post(f"/api/auth/{path}", json=body, headers=bearer(user)).status_code

    with TestClient(app) as client, ThreadPoolExecutor(20) as pool:
        assert Counter(pool.map(guess, range(20))) == {refusal: LIMIT, 429: 20 - LIMIT}
    engine.dispose()
