"""Bodies of user management and of the audit trail."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.enums import Role
from app.schemas.auth import Password
from app.schemas.common import PLAIN_TEXT, RowId

FullName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=PLAIN_TEXT)
]
# Stored in lower case: phone keyboards like to start a word with a capital letter.
Login = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, min_length=3, max_length=64, pattern=r"^[A-Za-z0-9._@+-]+$"
    ),
]
TelegramId = Annotated[int, Field(ge=1, lt=2**52)]  # Bot API, `User.id`: at most 52 significant bits


class AccountInput(BaseModel):
    """Refuses unknown fields: a misspelt one would otherwise change nothing and be answered with 200."""

    model_config = ConfigDict(extra="forbid")


class UserCreate(AccountInput):
    """A new account. Without a password it can only be opened through Telegram."""

    full_name: FullName
    login: Login
    role: Role
    password: Password | None = None
    operator_id: RowId | None = None
    telegram_id: TelegramId | None = None
    is_active: bool = True


class UserUpdate(AccountInput):
    """Changes only the fields that are sent.

    `null` removes `operator_id` and `telegram_id`; for the other fields it means "leave as it is".
    """

    full_name: FullName | None = None
    login: Login | None = None
    role: Role | None = None
    password: Password | None = None
    operator_id: RowId | None = None
    telegram_id: TelegramId | None = None
    is_active: bool | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    login: str
    role: Role
    operator_id: int | None
    telegram_id: int | None
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime


class AuditEntry(BaseModel):
    """One line of the trail. `user_name` is null for unknown callers and for the command line."""

    id: int
    at: datetime
    user_id: int | None
    user_name: str | None
    action: str
    object_type: str | None
    object_id: str | None
    ip: str | None
    detail: dict[str, Any]
