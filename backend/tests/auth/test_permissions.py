"""What each role may do (TZ 4.11) and how endpoints ask for it."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.api.deps import CurrentUser, require
from app.api.errors import ApiError
from app.core.permissions import ROLE_PERMISSIONS, Permission
from app.models import User
from app.models.enums import Role
from tests.auth.conftest import AddUser
from tests.auth.helpers import bearer, error_of


def current(role: Role, operator_id: int | None = None) -> CurrentUser:
    return CurrentUser(User(role=role, operator_id=operator_id))


def test_table_of_roles() -> None:
    assert {role: {str(p) for p in granted} for role, granted in ROLE_PERMISSIONS.items()} == {
        "admin": {
            "overview:view",
            "own:view",
            "all:view",
            "phones:view",
            "export",
            "import",
            "settings:manage",
            "users:manage",
            "tokens:manage",
        },
        "rahbar": {"overview:view", "own:view", "all:view", "phones:view", "export"},
        "operator": {"overview:view", "own:view"},
    }


def test_can() -> None:
    assert current(Role.RAHBAR).can(Permission.EXPORT)
    assert not current(Role.RAHBAR).can(Permission.IMPORT)


def test_operator_scope() -> None:
    assert current(Role.ADMIN).operator_scope is None
    assert current(Role.RAHBAR, operator_id=4).operator_scope is None  # a manager who also takes calls
    assert current(Role.OPERATOR, operator_id=4).operator_scope == 4


def test_unlinked_operator_never_looks_unlimited() -> None:
    """The link disappears by itself when the operator is deleted (ON DELETE SET NULL)."""
    with pytest.raises(ApiError, match="operator_not_linked"):
        _ = current(Role.OPERATOR).operator_scope


def refusal(check: Callable[[CurrentUser], CurrentUser], user: CurrentUser) -> tuple[int, str]:
    with pytest.raises(ApiError) as error:
        check(user)
    return error.value.status, error.value.code


def test_require_needs_every_permission() -> None:
    check = require(Permission.EXPORT, Permission.IMPORT)
    admin = current(Role.ADMIN)
    assert check(admin) is admin
    assert refusal(check, current(Role.RAHBAR)) == (403, "forbidden")


def test_require_refuses_an_unlinked_operator() -> None:
    linked = current(Role.OPERATOR, operator_id=4)
    assert require(Permission.OWN_VIEW)(linked) is linked
    assert refusal(require(Permission.OWN_VIEW), current(Role.OPERATOR)) == (403, "operator_not_linked")
    # What the role does not allow stays forbidden, linked or not.
    assert refusal(require(Permission.ALL_VIEW), current(Role.OPERATOR)) == (403, "forbidden")


def test_scope_in_an_endpoint(client: TestClient, add_user: AddUser) -> None:
    assert isinstance(client.app, FastAPI)

    @client.app.get("/api/sinov")
    def probe(user: Annotated[CurrentUser, Depends(require(Permission.OWN_VIEW))]) -> int | None:
        return user.operator_scope

    linked = add_user(Role.OPERATOR, "aziza")
    unlinked = add_user(Role.OPERATOR, "bekzod", operator_id=None)
    manager = add_user(Role.RAHBAR, "rahbar")
    assert client.get("/api/sinov", headers=bearer(linked)).json() == linked.operator_id
    assert client.get("/api/sinov", headers=bearer(manager)).json() is None
    refused = client.get("/api/sinov", headers=bearer(unlinked))
    assert error_of(refused) == (403, "operator_not_linked", {})
    # Signing in still works, so that the panel can explain what is wrong.
    assert client.get("/api/auth/me", headers=bearer(unlinked)).json()["operator_id"] is None
