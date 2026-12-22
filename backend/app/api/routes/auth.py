"""Signing in and out.

The browser gets a short-lived access token, which it keeps in memory, and a refresh token in a cookie that
scripts cannot read and that is sent to these endpoints only. Both stop working as soon as the password
changes, the account is deactivated or its owner signs out everywhere (`users.token_version`).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Request, Response, status

from app.api.deps import CurrentUser, Db, get_current_user
from app.api.errors import ApiError
from app.core.config import get_settings
from app.core.permissions import ROLE_PERMISSIONS, Permission
from app.core.security import TokenKind, create_token, token_lifetime
from app.models import User
from app.models.enums import Role
from app.schemas.auth import LoginRequest, PasswordChange, SessionOut, SessionUser, TelegramLogin
from app.services import audit, users

COOKIE_NAME = "tta_refresh"
COOKIE_PATH = "/api/auth"

router = APIRouter(prefix="/auth", tags=["auth"])

RefreshToken = Annotated[str | None, Cookie(alias=COOKIE_NAME)]
SignedIn = Annotated[CurrentUser, Depends(get_current_user)]


async def _turnstile() -> AsyncIterator[None]:
    yield


# Passwords are checked one at a time. Otherwise guesses sent in parallel would slip past the limit on
# attempts, and a burst of Argon2 checks (64 MiB each) could exhaust the memory of a small server.
one_password_at_a_time = Depends(_turnstile, max_concurrency=1, scope="function")


@router.post("/login", dependencies=[one_password_at_a_time])
def login(body: LoginRequest, request: Request, response: Response, db: Db) -> SessionOut:
    user = users.sign_in(db, body.login, body.password, request)
    db.commit()
    return _open_session(response, user)


@router.post("/telegram")
def login_with_telegram(body: TelegramLogin, request: Request, db: Db) -> SessionOut:
    """Automatic sign-in inside the Telegram Mini App.

    No refresh cookie: Telegram Web shows the panel in a frame, where browsers drop it. The Mini App signs
    in again with the same `initData` instead, and sends its expired access token along.
    """
    user = users.sign_in_with_telegram(db, body.init_data, request, previous_token=_bearer_token(request))
    db.commit()
    return _session(user)


@router.post("/refresh")
def refresh(response: Response, db: Db, token: RefreshToken = None) -> SessionOut:
    """Trade the cookie for a new access token; the cookie itself is renewed as well."""
    user = users.user_from_token(db, token, TokenKind.REFRESH)
    if user is None:
        raise ApiError(401, "not_authenticated")
    return _open_session(response, user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: Db, token: RefreshToken = None) -> None:
    """Forget this browser. Works without a valid session too: leaving must never fail.

    Only the cookie goes. A copy of it somewhere else keeps working, see `/logout-everywhere`. The Mini App
    has none: there the access token says who is leaving.
    """
    user = users.user_from_token(db, _bearer_token(request), TokenKind.ACCESS) or users.user_from_token(
        db, token, TokenKind.REFRESH
    )
    if user:
        audit.record(db, "logout", user=user, request=request)
        db.commit()
    _delete_refresh_cookie(response)


@router.post("/logout-everywhere", status_code=status.HTTP_204_NO_CONTENT)
def logout_everywhere(request: Request, response: Response, db: Db, current: SignedIn) -> None:
    """End all sessions of the account, this one included: for a computer left signed in or a copied cookie.

    The Mini App signs its user in again by itself. When a phone is lost, an administrator has to remove the
    link to Telegram as well.
    """
    users.end_sessions(db, current.row, request)
    db.commit()
    _delete_refresh_cookie(response)


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT, dependencies=[one_password_at_a_time])
def change_password(
    body: PasswordChange, request: Request, response: Response, db: Db, current: SignedIn
) -> None:
    """All other devices are signed out; this browser goes on with the new cookie (call `/refresh` next)."""
    users.change_password(db, current.row, body.current_password, body.new_password, request)
    db.commit()
    _set_refresh_cookie(response, current.row)


@router.get("/me")
def me(current: SignedIn) -> SessionUser:
    return _describe(current.row)


def _bearer_token(request: Request) -> str | None:
    """The access token of a caller who may also come without one."""
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    return token if scheme == "Bearer" else None


def _open_session(response: Response, user: User) -> SessionOut:
    _set_refresh_cookie(response, user)
    return _session(user)


def _session(user: User) -> SessionOut:
    return SessionOut(
        access_token=create_token(TokenKind.ACCESS, user.id, user.token_version),
        expires_in=int(token_lifetime(TokenKind.ACCESS).total_seconds()),
        user=_describe(user),
    )


def _set_refresh_cookie(response: Response, user: User) -> None:
    response.set_cookie(
        COOKIE_NAME,
        create_token(TokenKind.REFRESH, user.id, user.token_version),
        max_age=int(token_lifetime(TokenKind.REFRESH).total_seconds()),
        path=COOKIE_PATH,
        secure=get_settings().cookie_secure,
        httponly=True,
        samesite="strict",
    )


def _delete_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        COOKIE_NAME, path=COOKIE_PATH, secure=get_settings().cookie_secure, httponly=True, samesite="strict"
    )


def _describe(user: User) -> SessionUser:
    role = Role(user.role)
    return SessionUser(
        id=user.id,
        full_name=user.full_name,
        login=user.login,
        role=role,
        operator_id=user.operator_id,
        permissions=[permission for permission in Permission if permission in ROLE_PERMISSIONS[role]],
    )
