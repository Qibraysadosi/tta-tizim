"""Tokens that open the ingest API to bots (TZ 4.9).

An admin creates and revokes them; the database keeps only a hash. SHA-256 is enough for that: a token is
random and as long as the hash itself, so unlike a password it cannot be guessed. Functions change the
current transaction and leave the commit to the caller.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.core.clock import utc_now
from app.models import ApiToken, User
from app.schemas.tokens import TokenCreate
from app.services import audit

MARK = "tta_"  # tells people and secret scanners what a leaked string is
RANDOM_BYTES = 32  # 256 bits
SHOWN_CHARACTERS = 12  # of the token in the list, the mark included
USE_PRECISION = timedelta(minutes=1)


def create_token(db: Session, data: TokenCreate, *, actor: User, request: Request) -> tuple[ApiToken, str]:
    """A new token: its row, and the token itself, which nobody can read again later."""
    secret = MARK + secrets.token_urlsafe(RANDOM_BYTES)
    token = ApiToken(
        name=data.name,
        prefix=secret[:SHOWN_CHARACTERS],
        token_hash=_digest(secret),
        scopes=sorted(data.scopes),
        created_by_id=actor.id,
    )
    db.add(token)
    db.flush()
    _record(db, "token_created", token, actor, request)
    return token, secret


def revoke_token(db: Session, token_id: int, *, actor: User, request: Request) -> ApiToken:
    """Stop a token for good. The row stays in the list; revoking it again changes nothing."""
    token = db.get(ApiToken, token_id)
    if token is None:
        raise ApiError(404, "token_not_found")
    if token.revoked_at is None:
        token.revoked_at = utc_now()
        _record(db, "token_revoked", token, actor, request)
    return token


def find_token(db: Session, secret: str) -> ApiToken | None:
    """The token behind the text a caller has sent; None when it is unknown or revoked."""
    return db.scalar(
        select(ApiToken).where(ApiToken.token_hash == _digest(secret), ApiToken.revoked_at.is_(None))
    )


def use_token(db: Session, token: ApiToken) -> None:
    """Remember when the token was used, to the minute: bots may send many requests in a row.

    It is looked at once more: a request may have waited for its turn while the admin revoked the token.
    """
    db.refresh(token)
    if token.revoked_at is not None:
        raise ApiError(401, "token_invalid")
    now = utc_now()
    if token.last_used_at is None or now - token.last_used_at >= USE_PRECISION:
        token.last_used_at = now


def _digest(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def _record(db: Session, action: str, token: ApiToken, actor: User, request: Request) -> None:
    audit.record(
        db,
        action,
        user=actor,
        request=request,
        object_type="api_token",
        object_id=token.id,
        name=token.name,
        scopes=token.scopes,
    )
