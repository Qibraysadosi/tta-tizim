"""Password hashes, tokens and the caller's address."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from argon2 import PasswordHasher
from fastapi import Request

from app.core import security
from app.core.config import REPO_DIR, get_settings
from app.core.security import TokenClaims, TokenKind, client_ip, create_token, read_token, verify_password
from app.core.security import _hasher as production_hasher  # bound before the fixture replaces it

SECRET = "sinov-kaliti-" * 5


def test_only_the_right_password_matches() -> None:
    stored = security.hash_password("to'g'ri parol")
    assert stored.startswith("$argon2id$")
    assert "parol" not in stored
    assert verify_password("to'g'ri parol", stored)
    assert not verify_password("To'g'ri parol", stored)
    assert not verify_password("", stored)
    assert stored != security.hash_password("to'g'ri parol")  # salted


def test_production_hashing_follows_rfc_9106() -> None:
    parameters = (production_hasher.memory_cost, production_hasher.time_cost, production_hasher.parallelism)
    assert parameters == (64 * 1024, 3, 4)


def test_unknown_login_costs_one_real_check(
    monkeypatch: pytest.MonkeyPatch, cheap_hashing: PasswordHasher
) -> None:
    checked: list[str] = []

    class Spy:
        hash = staticmethod(cheap_hashing.hash)

        def verify(self, password_hash: str, password: str) -> bool:
            checked.append(password_hash)
            return cheap_hashing.verify(password_hash, password)

    monkeypatch.setattr(security, "_hasher", Spy())
    assert not verify_password("nimadir", None)
    assert len(checked) == 1
    assert checked[0].startswith("$argon2id$v=19$m=8,t=1,p=1$")  # the same parameters as real hashes


def test_stand_in_hash_never_lets_anybody_in(monkeypatch: pytest.MonkeyPatch) -> None:
    stand_in = security.hash_password("topildi")
    monkeypatch.setattr(security, "_stand_in_hash", lambda: stand_in)
    assert not verify_password("topildi", None)


def test_damaged_hash_is_a_mismatch() -> None:
    assert not verify_password("parol", "bu xesh emas")


def test_token_claims() -> None:
    token = create_token(TokenKind.ACCESS, 7, 3)
    claims = jwt.decode(token, options={"verify_signature": False})
    assert set(claims) == {"sub", "type", "ver", "iat", "exp"}
    assert (claims["sub"], claims["type"], claims["ver"]) == ("7", "access", 3)
    assert claims["exp"] - claims["iat"] == 30 * 60
    assert read_token(token, TokenKind.ACCESS) == TokenClaims(user_id=7, version=3)

    claims = jwt.decode(create_token(TokenKind.REFRESH, 7, 3), options={"verify_signature": False})
    assert (claims["type"], claims["exp"] - claims["iat"]) == ("refresh", 30 * 86400)


def test_token_works_only_for_its_own_purpose() -> None:
    assert read_token(create_token(TokenKind.REFRESH, 7, 0), TokenKind.ACCESS) is None
    assert read_token(create_token(TokenKind.ACCESS, 7, 0), TokenKind.REFRESH) is None


@pytest.mark.parametrize(("age", "valid"), [(29, True), (31, False)])
def test_token_expires(monkeypatch: pytest.MonkeyPatch, age: int, valid: bool) -> None:
    issued = datetime.now(UTC) - timedelta(minutes=age)
    monkeypatch.setattr(security, "utc_now", lambda: issued)
    assert (read_token(create_token(TokenKind.ACCESS, 7, 0), TokenKind.ACCESS) is not None) is valid


def test_an_expired_token_still_tells_whose_it_was(monkeypatch: pytest.MonkeyPatch) -> None:
    issued = datetime.now(UTC) - timedelta(days=2)
    with monkeypatch.context() as patch:
        patch.setattr(security, "utc_now", lambda: issued)
        old = create_token(TokenKind.ACCESS, 7, 3)
    assert read_token(old, TokenKind.ACCESS) is None
    assert read_token(old, TokenKind.ACCESS, even_expired=True) == TokenClaims(user_id=7, version=3)
    assert read_token(old, TokenKind.REFRESH, even_expired=True) is None
    monkeypatch.setattr(security, "_secret", lambda: SECRET)
    assert read_token(old, TokenKind.ACCESS, even_expired=True) is None


def test_link_to_a_report(monkeypatch: pytest.MonkeyPatch) -> None:
    link = create_token(TokenKind.REPORT_LINK, 7, 3, report_id=12)
    claims = jwt.decode(link, options={"verify_signature": False})
    assert (claims["type"], claims["report"], claims["exp"] - claims["iat"]) == ("report_link", 12, 5 * 60)
    assert read_token(link, TokenKind.REPORT_LINK) == TokenClaims(user_id=7, version=3, report_id=12)
    for session in (TokenKind.ACCESS, TokenKind.REFRESH):
        assert read_token(link, session) is None
        assert read_token(create_token(session, 7, 3), TokenKind.REPORT_LINK) is None


@pytest.mark.parametrize("token", ["", "x", "a.b.c", "ö.ü.ä", "\x00", "." * 5000])
def test_garbage_is_not_a_token(token: str) -> None:
    assert read_token(token, TokenKind.ACCESS) is None


def test_forged_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(security, "_secret", lambda: SECRET)
    now = int(datetime.now(UTC).timestamp())
    claims = {"sub": "1", "type": "access", "ver": 0, "iat": now, "exp": now + 600}
    assert read_token(jwt.encode(claims, SECRET, "HS256"), TokenKind.ACCESS) == TokenClaims(1, 0)

    assert read_token(jwt.encode(claims, SECRET[::-1], "HS256"), TokenKind.ACCESS) is None
    assert read_token(jwt.encode(claims, SECRET, "HS512"), TokenKind.ACCESS) is None
    assert read_token(jwt.encode(claims, None, "none"), TokenKind.ACCESS) is None
    for missing in claims:
        partial = {name: value for name, value in claims.items() if name != missing}
        assert read_token(jwt.encode(partial, SECRET, "HS256"), TokenKind.ACCESS) is None


def test_digest_depends_on_the_text_and_on_the_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    digest = security.keyed_digest("+998001234567")
    assert digest == security.keyed_digest("+998001234567")
    assert digest != security.keyed_digest("+998001234568")
    assert "1234567" not in digest
    monkeypatch.setattr(security, "_secret", lambda: SECRET)
    assert digest != security.keyed_digest("+998001234567")


SOCKET = "10.0.0.2"
CLIENT = "203.0.113.7"


@pytest.mark.parametrize(
    ("proxies", "forwarded", "expected"),
    [
        (0, [], SOCKET),
        (0, [CLIENT], SOCKET),  # nobody vouches for the header
        (1, [], SOCKET),
        (1, [CLIENT], CLIENT),
        (1, [f"6.6.6.6, {CLIENT}"], CLIENT),  # the left part was sent by the caller
        (1, [f"6.6.6.6,{CLIENT} "], CLIENT),
        (1, ["noma'lum"], SOCKET),
        (1, [f"{CLIENT}, "], SOCKET),
        (1, ["2001:DB8:0:7::0:1"], "2001:db8:0:7::/64"),  # its owner can change the rest at will
        (1, ["2001:db8:0:7:1:2:3:4"], "2001:db8:0:7::/64"),
        (1, [f"::ffff:{CLIENT}"], CLIENT),  # IPv4 written as IPv6
        (2, [f"6.6.6.6, {CLIENT}, 198.51.100.1"], CLIENT),
        (2, [f"6.6.6.6, {CLIENT}", "198.51.100.1"], CLIENT),  # the header may come in several lines
        (2, [CLIENT], SOCKET),  # fewer hops than configured: one proxy was bypassed
    ],
)
def test_client_ip(
    monkeypatch: pytest.MonkeyPatch, proxies: int, forwarded: list[str], expected: str
) -> None:
    monkeypatch.setattr(get_settings(), "trusted_proxy_count", proxies)
    headers = [(b"x-forwarded-for", line.encode()) for line in forwarded]
    assert client_ip(Request({"type": "http", "headers": headers, "client": (SOCKET, 50000)})) == expected


def test_address_of_a_direct_ipv6_connection() -> None:
    request = Request({"type": "http", "headers": [], "client": ("2001:db8:0:7::1", 50000)})
    assert client_ip(request) == "2001:db8:0:7::/64"


def test_container_leaves_forwarded_addresses_to_us() -> None:
    """uvicorn would believe local callers, whatever TRUSTED_PROXY_COUNT says."""
    lines = (REPO_DIR / "deploy" / "Dockerfile").read_text("utf-8").splitlines()
    [command] = [json.loads(line.removeprefix("CMD ")) for line in lines if line.startswith("CMD ")]
    assert command[0] == "uvicorn"
    assert "--no-proxy-headers" in command


def test_client_ip_without_a_connection() -> None:
    assert client_ip(Request({"type": "http", "headers": [], "client": None})) is None
