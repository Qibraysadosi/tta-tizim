"""Building blocks of sign-in: password hashes, signed session tokens, the caller's real address."""

from __future__ import annotations

import hmac
import secrets
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from functools import cache
from ipaddress import IPv4Address, ip_address, ip_network

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Request

from app.core.clock import utc_now
from app.core.config import get_settings

ALGORITHM = "HS256"
REQUIRED_CLAIMS = ["sub", "type", "ver", "iat", "exp"]

_hasher = PasswordHasher()  # Argon2id with the library's defaults (RFC 9106, 64 MiB)


class TokenKind(StrEnum):
    ACCESS = "access"
    REFRESH = "refresh"


@dataclass(frozen=True, slots=True)
class TokenClaims:
    """What a token says about its owner. The role is never among it: that is read from the database."""

    user_id: int
    version: int


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    """Check a password; None stands for an unknown login and costs just as much time as a real check."""
    try:
        _hasher.verify(password_hash or _stand_in_hash(), password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


def password_needs_rehash(password_hash: str | None) -> bool:
    """True when the hash was made with other Argon2 parameters than those in use now."""
    return password_hash is not None and _hasher.check_needs_rehash(password_hash)


@cache
def _stand_in_hash() -> str:
    return _hasher.hash(secrets.token_urlsafe())


def token_lifetime(kind: TokenKind) -> timedelta:
    settings = get_settings()
    if kind is TokenKind.ACCESS:
        return timedelta(minutes=settings.access_token_minutes)
    return timedelta(days=settings.refresh_token_days)


def create_token(kind: TokenKind, user_id: int, version: int) -> str:
    now = utc_now()
    claims = {
        "sub": str(user_id),
        "type": kind,
        "ver": version,
        "iat": now,
        "exp": now + token_lifetime(kind),
    }
    return jwt.encode(claims, _secret(), algorithm=ALGORITHM)


def read_token(token: str, kind: TokenKind) -> TokenClaims | None:
    """Claims of a genuine, unexpired token of this kind; None for anything else."""
    try:
        claims = jwt.decode(token, _secret(), algorithms=[ALGORITHM], options={"require": REQUIRED_CLAIMS})
    except jwt.InvalidTokenError:
        return None
    if claims["type"] != kind:
        return None
    return TokenClaims(user_id=int(claims["sub"]), version=claims["ver"])


def keyed_digest(text: str) -> str:
    """Stand-in for a text that must not be stored: comparable, but unreadable without the secret key."""
    return hmac.new(_secret().encode(), text.encode(), "sha256").hexdigest()[:32]


def client_ip(request: Request) -> str | None:
    """Where the person is connected from, as far as it can be trusted.

    Every proxy appends the address it was contacted from to X-Forwarded-For. Only the last
    `trusted_proxy_count` entries come from our own proxies; whatever stands further left was sent by the
    caller and may be invented. Without a usable entry the address of the connection itself is taken.

    uvicorn has to run with `--no-proxy-headers`. Otherwise it believes the header of every caller on the same
    machine and puts the invented address in place of the connection's before we see it.
    """
    connection = request.client.host if request.client else None
    hops = get_settings().trusted_proxy_count
    forwarded = ",".join(request.headers.getlist("x-forwarded-for")).split(",")
    trusted = forwarded[-hops] if 0 < hops <= len(forwarded) else ""
    return _canonical(trusted) or _canonical(connection or "") or connection


def _canonical(address: str) -> str | None:
    """What counts as one caller: an IPv4 address or an IPv6 network (/64). None when the text is no address.

    Inside its network an IPv6 device picks addresses freely: most take a new one every day, and a guesser
    could take one for every attempt.
    """
    try:
        parsed = ip_address(address.strip())
    except ValueError:
        return None
    ipv4 = parsed if isinstance(parsed, IPv4Address) else parsed.ipv4_mapped
    return str(ipv4 or ip_network((parsed, 64), strict=False))


def _secret() -> str:
    return get_settings().secret_key.get_secret_value()
