"""Panel accounts: signing in with a limit on attempts, sessions, passwords, user management (TZ 4.11, 4.12).

Functions change the current transaction and leave the commit to the caller. The exception is a failed
sign-in: it is committed at once, because the limit on attempts counts the failures in the audit trail.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from fastapi import Request
from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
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
# What guessers try first, always with digits or signs around it: "Parol2026!", "qwerty123". The limit on
# attempts leaves them about 500 a day from one address, enough for a list of such passwords.
COMMON_PASSWORDS = frozenset(
    {"admin", "administrator", "allah", "assalom", "bismillah", "iloveyou", "muhammad", "operator"}
    | {"ozbekiston", "panel", "parol", "password", "qazwsx", "qwer", "qwert", "qwerty", "qwertyui"}
    | {"qwertyuiop", "rahbar", "salom", "tashkent", "toshkent", "uzbekistan", "zxcvbnm"}
)
MIN_DIFFERENT_CHARACTERS = 5
# A whole office may share one address, so an address is allowed more failures than a single login.
IP_LIMIT_FACTOR = 5
# Failures of one login from all addresses together: whoever has many addresses to guess from is stopped too.
LOGIN_LIMIT_FACTOR = 10
# That limit spares the addresses where the login was used lately, or anybody could lock its owner out.
KNOWN_ADDRESS_AGE = timedelta(days=90)
# All sign-ins from the Mini App are counted under this name. It has capital letters, which no login has.
MINI_APP = "Telegram Mini App"
# Nobody can guess a signature of Telegram, so the trail keeps only so many lines about forgeries in a window.
# With a line for each a stranger with thousands of addresses would fill the disk of the database.
MAX_FORGERIES = 500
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
    _limit_attempts(db, digest, client_ip(request), one_account=True)
    user = db.scalar(_locked(select(User).where(User.login == login)))
    genuine = verify_password(password, user.password_hash if user else None)
    if user and user.is_active and genuine:
        return user
    audit.record(db, audit.LOGIN_FAILED, user=user, request=request, object_type="login", object_id=digest)
    db.commit()
    return None


def sign_in_with_telegram(
    db: Session, init_data: str, request: Request, *, previous_token: str | None = None
) -> User:
    """The account linked to the Telegram user who opened the Mini App.

    Forged data counts as a failed sign-in of this address, and only forged data is refused for it: a whole
    office shares an address, and whoever has data signed by Telegram has nothing to guess. A genuine but
    unknown Telegram user learns his own id: the administrator needs it to link the account.

    An open Mini App comes back with the same data whenever its access token (`previous_token`) has expired.
    That is no new sign-in, just as a renewal by cookie is none: the trail would fill up with one line for
    every half hour. Whoever has the data without the token does leave a line.
    """
    settings = get_settings()
    # Empty is as good as absent: anybody can compute a signature made with an empty key.
    if not settings.telegram_bot_token:
        raise ApiError(503, "telegram_not_configured")
    digest = keyed_digest(MINI_APP)
    try:
        telegram_id = telegram_user_id(
            init_data,
            settings.telegram_bot_token.get_secret_value(),
            now=utc_now(),
            max_age=timedelta(minutes=settings.telegram_init_max_age_minutes),
        )
    except InitDataError as error:
        # An app left open for a day is not an attack.
        if error.code == "telegram_data_invalid":
            _limit_attempts(db, digest, client_ip(request), one_account=False)
            if _are_forgeries_few(db, digest):
                audit.record(db, audit.LOGIN_FAILED, request=request, object_type="login", object_id=digest)
                db.commit()
        raise ApiError(401, error.code) from None
    user = db.scalar(select(User).where(User.telegram_id == telegram_id, User.is_active))
    if user is None:
        raise ApiError(403, "telegram_not_linked", telegram_id=telegram_id)
    previous = read_token(previous_token, TokenKind.ACCESS, even_expired=True) if previous_token else None
    if previous is None or (previous.user_id, previous.version) != (user.id, user.token_version):
        user.last_login_at = utc_now()
        audit.record(
            db, audit.LOGIN, user=user, request=request, object_type="login", object_id=digest, via="telegram"
        )
    return user


def _limit_attempts(db: Session, login_digest: str, ip: str | None, *, one_account: bool) -> None:
    """Refuse an attempt while one of the limits on failures is used up.

    Counted are the failures of this login from this address since its last success there, of this address
    with any login, and of this login from anywhere. The last number means nothing when many people share the
    digest, hence `one_account`.
    """
    settings = get_settings()
    limit = settings.login_max_attempts
    window = timedelta(minutes=settings.login_window_minutes)
    now = utc_now()
    same_login, same_address = AuditLog.object_id == login_digest, AuditLog.ip == ip
    last_success = db.scalar(
        select(func.max(AuditLog.id)).where(
            AuditLog.action == audit.LOGIN, same_login, same_address, AuditLog.at > now - KNOWN_ADDRESS_AGE
        )
    )
    failures = (
        select(AuditLog.at)
        .where(AuditLog.action == audit.LOGIN_FAILED, AuditLog.at > now - window)
        .order_by(AuditLog.id.desc())
    )
    counted = [
        (failures.where(same_login, same_address, AuditLog.id > (last_success or 0)), limit),
        (failures.where(same_address), limit * IP_LIMIT_FACTOR),
    ]
    if one_account and last_success is None:
        counted.append((failures.where(same_login), limit * LOGIN_LIMIT_FACTOR))
    audit.refuse_too_many(db, counted, window, "too_many_attempts")


def _are_forgeries_few(db: Session, digest: str) -> bool:
    lately = AuditLog.at > utc_now() - timedelta(minutes=get_settings().login_window_minutes)
    recorded = select(AuditLog.id).where(
        AuditLog.action == audit.LOGIN_FAILED, AuditLog.object_id == digest, lately
    )
    return db.scalar(recorded.offset(MAX_FORGERIES - 1).limit(1)) is None


def user_from_token(db: Session, token: str | None, kind: TokenKind) -> User | None:
    """The user a token was issued to; None when it is absent, invalid, expired or revoked."""
    claims = read_token(token, kind) if token else None
    user = db.get(User, claims.user_id) if claims else None
    if claims and user and user.is_active and user.token_version == claims.version:
        return user
    return None


def end_sessions(db: Session, user: User, request: Request) -> None:
    """Sign an account out on every device, and wherever else a copy of its cookie may be."""
    user = db.scalars(_locked(select(User).where(User.id == user.id))).one()
    user.token_version += 1
    audit.record(db, "logout_everywhere", user=user, request=request)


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
    if _is_easy_to_guess(password.lower(), user.login):
        raise ApiError(400, "password_too_simple")
    user.password_hash = hash_password(password)
    user.token_version += 1


def _is_easy_to_guess(password: str, login: str) -> bool:
    """Without letters it is mostly a birthday or a phone number, which others know."""
    letters = "".join(filter(str.isalpha, password))
    is_monotonous = len(set(password)) < MIN_DIFFERENT_CHARACTERS
    return not letters or is_monotonous or letters in COMMON_PASSWORDS or login in password


# --- User management ----------------------------------------------------------------------------------


def create_user(db: Session, data: UserCreate, *, actor: User | None, request: Request | None) -> User:
    """Add an account. `actor` is None when it is created from the command line."""
    _check_unique(db, login=data.login, telegram_id=data.telegram_id)
    _check_operator(db, data.role, data.operator_id)
    user = User(**data.model_dump(exclude={"password"}), token_version=0)
    if data.password is not None:
        _set_password(user, data.password)
    _check_way_in(user)
    db.add(user)
    _store(db, login=data.login, telegram_id=data.telegram_id)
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
    # One change at a time: whoever wants to make one has to lock the oldest account first. Otherwise the last
    # two admins could demote each other at the same moment, and requests could wait for each other for ever.
    db.scalar(_locked(select(User).order_by(User.id).limit(1)))
    user = db.scalar(_locked(select(User).where(User.id == user_id)))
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

    # Whoever holds a lost phone has to be out at once, not when the access token of the Mini App expires.
    loses_telegram = "telegram_id" in changes and user.telegram_id is not None
    for name, value in changes.items():
        setattr(user, name, value)
    if data.password is not None:
        _set_password(user, data.password)
    if changes.get("is_active") is False or loses_telegram:
        user.token_version += 1
    if "telegram_id" in changes:
        _check_way_in(user)
    _store(db, login=changes.get("login"), telegram_id=changes.get("telegram_id"))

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


def _store(db: Session, *, login: str | None, telegram_id: int | None) -> None:
    """Write the account. Another request may have taken the login since `_check_unique` looked."""
    try:
        db.flush()
    except IntegrityError:
        db.rollback()  # PostgreSQL answers nothing more in a transaction with an error
        _check_unique(db, login=login, telegram_id=telegram_id)
        raise


def _check_way_in(user: User) -> None:
    """Without a password and without Telegram nobody could ever open the account."""
    if user.password_hash is None and user.telegram_id is None:
        raise ApiError(400, "password_required")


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
        others = select(User.id).where(User.role == Role.ADMIN, User.is_active, User.id != user.id)
        if db.scalar(others.limit(1)) is None:
            raise ApiError(409, "last_admin")


def _locked(accounts: Select[tuple[User]]) -> Select[tuple[User]]:
    """The accounts as they are now, closed to all other changes until the end of the transaction.

    Hashing a password takes a while. Without the lock, a password change that began before an administrator's
    reset could be written after it and undo it, which is just what an intruder in the account would try.

    FOR NO KEY UPDATE and not FOR UPDATE: every line of the audit trail refers to an account. A stronger lock
    would hold up the lines of other requests, until two of these wait for each other.

    SQLite, used for local work only, has no such locks. There two admins can even demote each other at the
    same moment; `python -m app.cli create-admin` opens the panel again.
    """
    return accounts.with_for_update(key_share=True).execution_options(populate_existing=True)
