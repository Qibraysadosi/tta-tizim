"""Several large documents at once would stop the panel for everybody (TZ 4.10)."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.api.routes import reports
from app.db.base import Base
from app.db.session import build_engine, get_sessionmaker
from app.main import create_app
from app.models import User
from app.models.enums import Role
from app.services.exports.documents import Document
from tests.auth.helpers import bearer

DAILY = {"kind": "daily_pdf", "day": "2026-12-07"}


@pytest.fixture
def sessions(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    """A database with one connection per session, unlike the shared in-memory one."""
    engine = build_engine(f"sqlite:///{tmp_path / 'navbat.sqlite3'}")
    Base.metadata.create_all(engine)
    yield sessionmaker(engine, expire_on_commit=False)
    engine.dispose()


def test_two_documents_at_a_time(
    sessions: sessionmaker[Session], data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manager = User(role=Role.RAHBAR, login="malika", full_name="Malika")
    operator = User(role=Role.OPERATOR, login="aziza", full_name="Aziza")
    with sessions.begin() as db:
        db.add_all([manager, operator])
    app = create_app()
    app.dependency_overrides[get_sessionmaker] = lambda: sessions
    running, most, lock, finish = 0, 0, threading.Lock(), threading.Event()

    def slow_document(*_args: object) -> Document:
        nonlocal running, most
        with lock:
            running += 1
            most = max(most, running)
        finish.wait(20)
        with lock:
            running -= 1
        return Document("sinov.pdf", None, None, lambda stream: None)

    monkeypatch.setattr(reports, "_make", slow_document)

    def order(user: User) -> int:
        return client.post("/api/reports", json=DAILY, headers=bearer(user)).status_code

    with TestClient(app) as client, ThreadPoolExecutor(6) as pool:
        waiting = [pool.submit(order, manager) for _ in range(5)]
        deadline = time.monotonic() + 20
        while running < 2 and time.monotonic() < deadline:
            time.sleep(0.01)
        # Whoever may not order anything hears so at once, and the other pages go on.
        assert order(operator) == 403
        assert client.post("/api/reports", json=DAILY).status_code == 401
        assert client.get("/api/reports", headers=bearer(manager)).status_code == 200
        assert not any(answer.done() for answer in waiting)
        finish.set()
        assert [answer.result() for answer in waiting] == [201] * 5
    assert most == 2
