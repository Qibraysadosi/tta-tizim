"""Fixtures of the settings tests: the page as the owner sees it, the audit trail, real imports."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.models import AuditLog, User
from app.models.enums import SourceCode
from tests.auth.helpers import bearer, error_of
from tests.factories import make_source, make_user
from tests.importers.conftest import Imports


def postgres(test: Any) -> Any:
    """Mark for tests about locks: a single in-memory SQLite connection has none."""
    skip = pytest.mark.skipif("TEST_POSTGRES_URL" not in os.environ, reason="TEST_POSTGRES_URL is not set")
    return pytest.mark.postgres(skip(test))


class Page:
    """The settings page of a signed-in admin. Background jobs are finished when an answer arrives."""

    def __init__(self, client: TestClient, admin: User) -> None:
        self._client, self.admin = client, admin

    def _send(self, method: str, path: str, body: Any = None, **params: Any) -> Any:
        url = f"/api/settings{path}"
        return self._client.request(method, url, json=body, params=params, headers=bearer(self.admin))

    def get(self, path: str = "", **params: Any) -> Any:
        response = self._send("GET", path, **params)
        assert response.status_code == 200, response.text
        return response.json()

    def send(self, method: str, path: str, body: Any = None, *, status: int = 200) -> Any:
        """The answer of a change that has to succeed."""
        response = self._send(method, path, body)
        assert response.status_code == status, response.text
        return response.json()

    def refused(self, method: str, path: str, body: Any = None) -> tuple[int, str, dict[str, Any]]:
        """(status, code, params) of a change that has to be refused with a code of ours."""
        return error_of(self._send(method, path, body))

    def status(self, method: str, path: str, body: Any = None, **params: Any) -> int:
        return int(self._send(method, path, body, **params).status_code)


@pytest.fixture
def page(client: TestClient, db: Session) -> Page:
    admin = make_user(db)
    for code in SourceCode:
        make_source(db, code)
    db.commit()
    return Page(client, admin)


Trail = Callable[[], list[tuple[str, str | None, dict[str, Any]]]]


@pytest.fixture
def trail(db: Session) -> Trail:
    """(action, object id, detail) of everything in the audit trail, oldest first."""

    def lines() -> list[tuple[str, str | None, dict[str, Any]]]:
        db.expire_all()
        return [
            (line.action, line.object_id, line.detail)
            for line in db.scalars(select(AuditLog).order_by(AuditLog.id))
        ]

    return lines


@pytest.fixture
def imports(session_factory: sessionmaker[Session], data_dir: Path) -> Imports:
    return Imports(session_factory, data_dir / "uploads")
