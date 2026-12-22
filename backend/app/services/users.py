"""Panel accounts: signing in with a limit on attempts, sessions, passwords, user management (TZ 4.11, 4.12).

Functions change the current transaction and leave the commit to the caller. The exception is a failed
sign-in: it is committed at once, because the limit on attempts counts the failures in the audit trail.
"""

from __future__ import annotations

import math
from datetime import timedelta
from typing import Any

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.core.clock import utc_now
from app.core.config import get_settings
from app.core.security import (
    TokenKind,
    client_ip,
    hash_password,
    keyed_digest,
    password_needs_rehash,
    read_token,
    verify_password,
)
from app.models import AuditLog, Operator, User
from app.models.enums import Role
from app.schemas.users import UserCreate, UserUpdate
from app.services import audit
from app.services.telegram_auth import InitDataError, telegram_user_id

MIN_PASSWORD_LENGTH = 8
# A whole office may share one address, so an address is allowed more failures than a single login.
IP_LIMIT_FACTOR = 5
# For these fields of a change request null is a value ("remove"), not "leave as it is".
REMOVABLE = {"operator_id", "telegram_id"}


# --- Signing in ---------------------------------------------------------------------------------------


def sign_in(db: Session, login: str, password: str, request: Request) -> User:
    user = verify_credentials(db, login, password, request)
    if user is None:
        raise ApiError(401, "login_failed")
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    user.last_login_at = utc_now()
    audit.record(
        db, audit.LOGIN, user=user, request=request, object_type="login", object_id=keyed_digest(login)
    )
    return user


def verify_credentials(db: Session, login: str, password: str, request: Request) -> User | None:
    """The active user with this login and password; otherwise None, and the failure is on record.

    Unknown login, wrong password and deactivated account cannot be told apart from the outside. The trail
    keeps a digest of the login instead of its text: people do type passwords and phone numbers there.
    """
    digest = keyed_digest(login)
    _limit_attempts(db, digest, client_ip(request))
    user = db.scalar(select(User).where(User.login == login))
    genuine = verify_password(password, user.password_hash if user else None)
    if user and user.is_active and genuine:
        return user
    audit.record(db, audit.LOGIN_FAILED, user=user, request=request, object_type="login", object_id=digest)
    db.commit()
    return None


def sign_in_with_telegram(db: Session, init_data: str, request: Request) -> User:
    """The account linked to the Telegram user who opened the Mini App.

    Forged data counts as a failed sign-in of this address. A genuine but unknown Telegram user learns his own
    id: the administrator needs it to link the account.
    """
    settings = get_settings()
    # Empty is as good as absent: anybody can compute a signature made with an empty key.
    if not settings.telegram_bot_token:
        raise ApiError(503, "telegram_not_configured")
    digest = keyed_digest("telegram")
    _limit_attempts(db, digest, client_ip(request))
    try:
        telegram_id = telegram_user_id(
            init_data,
            settings.telegram_bot_token.get_secret_value(),
            now=utc_now(),
            max_age=timedelta(minutes=settings.telegram_init_max_age_minutes),
        )
    except InitDataError as error:
        if error.code == "telegram_data_invalid":  # an app left open for a day is not an attack
            audit.record(db, audit.LOGIN_FAILED, request=request, object_type="login", object_id=digest)
            db.commit()
        raise ApiError(401, error.code) from None
    user = db.scalar(select(User).where(User.telegram_id == telegram_id, User.is_active))
    if user is None:
        raise ApiError(403, "telegram_not_linked", telegram_id=telegram_id)
    user.last_login_at = utc_now()
    audit.record(
        db, audit.LOGIN, user=user, request=request, object_type="login", object_id=digest, via="telegram"
    )
    return user


def _limit_attempts(db: Session, login_digest: str, ip: str | None) -> None:
    """Refuse an attempt while the login (from this address) or the address has used up its failures."""
    settings = get_settings()
    limit = settings.login_max_attempts
    window = timedelta(minutes=settings.login_window_minutes)
    now = utc_now()
    recent = (AuditLog.ip == ip, AuditLog.at > now - window)
    last_success = (
        select(func.coalesce(func.max(AuditLog.id), 0))
        .where(AuditLog.action == audit.LOGIN, AuditLog.object_id == login_digest, *recent)
        .scalar_subquery()
    )
    of_address = (
        select(AuditLog.at).where(AuditLog.action == audit.LOGIN_FAILED, *recent).order_by(AuditLog.id.desc())
    )
    of_login = of_address.where(AuditLog.object_id == login_digest, AuditLog.id > last_success)

    # A limit of N is used up when there is an N-th newest failure; that one has to leave the window first.
    decisive = [
        db.scalar(of_login.offset(limit - 1).limit(1)),
        db.scalar(of_address.offset(limit * IP_LIMIT_FACTOR - 1).limit(1)),
    ]
    blocking = [moment for moment in decisive if moment]
    if blocking:
        seconds = math.ceil((max(blocking) + window - now).total_seconds())
        raise ApiError(
            429, "too_many_attempts", headers={"Retry-After": str(seconds)}, retry_after_seconds=seconds
        )


def user_from_token(db: Session, token: str | None, kind: TokenKind) -> User | None:
    """The user a token was issued to; None when it is absent, invalid, expired or revoked."""
    claims = read_token(token, kind) if token else None
    user = db.get(User, claims.user_id) if claims else None
    if claims and user and user.is_active and user.token_version == claims.version:
        return user
    return None


# --- Passwords ----------------------------------------------------------------------------------------


def change_password(
    db: Session, user: User, current_password: str, new_password: str, request: Request
) -> None:
    """Replace one's own password. Wrong guesses of the current one count as failed sign-ins."""
    if verify_credentials(db, user.login, current_password, request) is None:
        raise ApiError(400, "wrong_password")
    _set_password(user, new_password)
    audit.record(db, "password_changed", user=user, request=request, object_type="user", object_id=user.id)


def _set_password(user: User, password: str) -> None:
    """Apply the password policy and end every session that was opened with the old password."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ApiError(400, "password_too_short", min_length=MIN_PASSWORD_LENGTH)
    if password.lower() == user.login:
        raise ApiError(400, "password_equals_login")
    user.password_hash = hash_password(password)
    user.token_version += 1


# --- User management ----------------------------------------------------------------------------------


def create_user(db: Session, data: UserCreate, *, actor: User | None, request: Request | None) -> User:
    """Add an account. `actor` is None when it is created from the command line."""
    _check_unique(db, login=data.login, telegram_id=data.telegram_id)
    _check_operator(db, data.role, data.operator_id)
    user = User(**data.model_dump(exclude={"password"}), token_version=0)
    if data.password is not None:
        _set_password(user, data.password)
    elif data.telegram_id is None:
        raise ApiError(400, "password_required")
    db.add(user)
    db.flush()
    audit.record(
        db,
        "user_created",
        user=actor,
        request=request,
        object_type="user",
        object_id=user.id,
        login=user.login,
        role=user.role,
    )
    return user


def update_user(
    db: Session, user_id: int, data: UserUpdate, *, actor: User | None, request: Request | None
) -> User:
    """Change an account. Accounts are never deleted: the trail and old imports refer to them."""
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(404, "user_not_found")
    sent = data.model_dump(exclude_unset=True, exclude={"password"})
    changes = {
        name: value
        for name, value in sent.items()
        if (value is not None or name in REMOVABLE) and value != getattr(user, name)
    }
    _check_unique(db, login=changes.get("login"), telegram_id=changes.get("telegram_id"))
    if changes.keys() & {"role", "operator_id"}:
        _check_operator(db, changes.get("role", user.role), changes.get("operator_id", user.operator_id))
    _check_admin_rights(db, user, changes, actor)

    for name, value in changes.items():
        setattr(user, name, value)
    if data.password is not None:
        _set_password(user, data.password)
    if changes.get("is_active") is False:
        user.token_version += 1

    changed = sorted(changes) + (["password"] if data.password is not None else [])
    if changed:
        audit.record(
            db,
            "user_updated",
            user=actor,
            request=request,
            object_type="user",
            object_id=user.id,
            changed=changed,
            login=user.login,
            role=user.role,
            is_active=user.is_active,
        )
    return user


def _check_unique(db: Session, *, login: str | None, telegram_id: int | None) -> None:
    if login is not None and db.scalar(select(User.id).where(User.login == login)):
        raise ApiError(409, "login_taken")
    if telegram_id is not None and db.scalar(select(User.id).where(User.telegram_id == telegram_id)):
        raise ApiError(409, "telegram_id_taken")


def _check_operator(db: Session, role: Role, operator_id: int | None) -> None:
    """Operators see only their own figures, so the account must say which operator it belongs to."""
    if operator_id is None:
        if role == Role.OPERATOR:
            raise ApiError(400, "operator_required")
    elif db.get(Operator, operator_id) is None:
        raise ApiError(400, "operator_not_found")


def _check_admin_rights(db: Session, user: User, changes: dict[str, Any], actor: User | None) -> None:
    """Admins cannot lock themselves out by accident, and at least one active admin always remains."""
    deactivated = changes.get("is_active") is False
    demoted = user.role == Role.ADMIN and "role" in changes
    if actor and actor.id == user.id and deactivated:
        raise ApiError(409, "cannot_deactivate_self")
    if actor and actor.id == user.id and demoted:
        raise ApiError(409, "cannot_demote_self")
    if user.role == Role.ADMIN and user.is_active and (deactivated or demoted):
        # The rows are locked, so two admins cannot demote each other at the same moment.
        admins = select(User.id).where(User.role == Role.ADMIN, User.is_active).order_by(User.id)
        if set(db.scalars(admins.with_for_update())) <= {user.id}:
            raise ApiError(409, "last_admin")
