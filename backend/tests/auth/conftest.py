"""Fixtures of the sign-in tests: cheap password hashing, a clock that can be moved, accounts."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from argon2 import PasswordHasher
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import security
from app.models import AuditLog, Operator, User
from app.models.enums import Role
from tests.auth.helpers import PASSWORD

AddUser = Callable[..., User]
Trail = Callable[..., list[AuditLog]]


@pytest.fixture(autouse=True)
def cheap_hashing(monkeypatch: pytest.MonkeyPatch) -> PasswordHasher:
    """Real Argon2 with minimal cost: a real check takes a tenth of a second, and there are hundreds."""
    hasher = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)
    monkeypatch.setattr(security, "_hasher", hasher)
    security._stand_in_hash.cache_clear()
    return hasher


class Clock:
    """Stands still until a test moves it."""

    def __init__(self) -> None:
        self.now = datetime(2026, 12, 22, 5, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    """Time as the services see it. Tokens keep the real time, because PyJWT checks them against it."""
    clock = Clock()
    monkeypatch.setattr("app.services.users.utc_now", clock)
    monkeypatch.setattr("app.services.audit.utc_now", clock)
    return clock


@pytest.fixture
def add_user(db: Session) -> AddUser:
    """`add_user(Role.OPERATOR, "aziza")` stores an account that can sign in with PASSWORD."""

    def add(role: Role = Role.ADMIN, login: str = "aziza", **values: Any) -> User:
        if role is Role.OPERATOR and "operator_id" not in values:
            operator = Operator(display_name=f"Operator {login}")
            db.add(operator)
            db.flush()
            values["operator_id"] = operator.id
        password = values.pop("password", PASSWORD)
        values.setdefault("full_name", f"Sinov {login.title()}")
        values.setdefault("password_hash", password and security.hash_password(password))
        user = User(role=role, login=login, **values)
        db.add(user)
        db.commit()
        return user

    return add


@pytest.fixture
def trail(db: Session) -> Trail:
    """Lines of the audit trail in order, optionally of one action."""

    def lines(action: str | None = None) -> list[AuditLog]:
        db.expire_all()
        query = select(AuditLog).order_by(AuditLog.id)
        return list(db.scalars(query.where(AuditLog.action == action) if action else query))

    return lines
