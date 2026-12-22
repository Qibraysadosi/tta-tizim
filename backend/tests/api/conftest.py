"""Fixtures of the page tests: a clock that stands still, the panel as a user sees it, a small call centre."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import User
from app.models.enums import Role
from tests.api.world import NOW, World, build_world
from tests.auth.helpers import bearer, error_of
from tests.factories import make_user


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> None:
    """It is always Tuesday 22 December 2026, 15:00. Only tokens keep the real time, as PyJWT does."""
    for module in (
        "core.clock",
        "services.metrics.leads",
        "services.importers.freshness",
        "services.overview",
    ):
        monkeypatch.setattr(f"app.{module}.utc_now", lambda: NOW)


class Panel:
    """The panel as one signed-in user sees it."""

    def __init__(self, client: TestClient, user: User) -> None:
        self._client, self._headers = client, bearer(user)

    def get(self, path: str, **params: Any) -> Any:
        """The answer of a request that has to succeed. `from_` stands for the parameter `from`."""
        response = self._client.get(f"/api{path}", params=_named(params), headers=self._headers)
        assert response.status_code == 200, response.text
        return response.json()

    def refused(self, path: str, **params: Any) -> tuple[int, str, dict[str, Any]]:
        """(status, code, params) of a request that has to fail with a code of ours."""
        return error_of(self._client.get(f"/api{path}", params=_named(params), headers=self._headers))

    def status(self, path: str, **params: Any) -> int:
        return self._client.get(f"/api{path}", params=_named(params), headers=self._headers).status_code


def _named(params: dict[str, Any]) -> dict[str, Any]:
    return {name.rstrip("_"): value for name, value in params.items()}


OpenPanel = Callable[..., Panel]


@pytest.fixture
def open_panel(client: TestClient, db: Session) -> OpenPanel:
    """`open_panel(Role.OPERATOR, operator_id=5)` signs a new user in."""

    def sign_in(role: Role, **values: Any) -> Panel:
        user = make_user(db, role, **values)
        db.commit()
        return Panel(client, user)

    return sign_in


@pytest.fixture
def rahbar(open_panel: OpenPanel) -> Panel:
    return open_panel(Role.RAHBAR)


@pytest.fixture
def world(db: Session) -> World:
    return build_world(db)


@pytest.fixture
def aziza(open_panel: OpenPanel, world: World) -> Panel:
    """The operator Aziza of the call centre."""
    return open_panel(Role.OPERATOR, operator_id=world.aziza)
