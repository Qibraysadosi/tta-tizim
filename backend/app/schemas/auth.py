"""Bodies of the sign-in endpoints."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.core.permissions import Permission
from app.models.enums import Role
from app.schemas.common import PLAIN_TEXT

# Only bounded, not judged: whether a new password is good enough is decided in services/users.py.
Password = Annotated[str, Field(max_length=200)]


class LoginRequest(BaseModel):
    """Accepts any text as a login, so that a mistyped one gets the same answer as a wrong password."""

    login: Annotated[
        str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=64, pattern=PLAIN_TEXT)
    ]
    password: Password


class TelegramLogin(BaseModel):
    init_data: str = Field(max_length=8192, description="`Telegram.WebApp.initData`, unchanged")


class PasswordChange(BaseModel):
    current_password: Password
    new_password: Password


class SessionUser(BaseModel):
    """The signed-in person. `permissions` tell the interface what to offer; the API checks them again."""

    id: int
    full_name: str
    login: str
    role: Role
    operator_id: int | None
    permissions: list[Permission]


class SessionOut(BaseModel):
    access_token: str
    expires_in: int = Field(description="Lifetime of the access token in seconds")
    user: SessionUser
