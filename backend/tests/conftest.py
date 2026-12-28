"""Shared fixtures: a fresh in-memory SQLite per test, or PostgreSQL when TEST_POSTGRES_URL is set.

With `pytest -n auto` every worker of pytest-xdist gets a PostgreSQL database of its own.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, event, make_url, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["ENVIRONMENT"] = "test"
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-for-hs256")
os.environ["COOKIE_SECURE"] = "false"

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_sessionmaker
from app.main import create_app


def _own_database(shared_url: str, worker: str) -> str:
    url = make_url(shared_url)
    name = f"{url.database}_{worker}"
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        if not connection.scalar(text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}):
            connection.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()
    return url.set(database=name).render_as_string(hide_password=False)


if "TEST_POSTGRES_URL" in os.environ and "PYTEST_XDIST_WORKER" in os.environ:
    os.environ["TEST_POSTGRES_URL"] = _own_database(
        os.environ["TEST_POSTGRES_URL"], os.environ["PYTEST_XDIST_WORKER"]
    )
POSTGRES_URL = os.environ.get("TEST_POSTGRES_URL")


@pytest.fixture
def engine() -> Iterator[Engine]:
    """Empty schema built from the models. Runs on PostgreSQL when TEST_POSTGRES_URL is given."""
    if POSTGRES_URL:
        engine = create_engine(POSTGRES_URL)
        Base.metadata.drop_all(engine)
    else:
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    with session_factory() as session:
        yield session


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point uploads and generated reports at a temporary directory."""
    monkeypatch.setattr(get_settings(), "data_dir", tmp_path)
    return tmp_path


@pytest.fixture
def client(session_factory: sessionmaker[Session], data_dir: Path) -> Iterator[TestClient]:
    """API client whose requests use the test database."""
    app = create_app()
    app.dependency_overrides[get_sessionmaker] = lambda: session_factory
    with TestClient(app) as test_client:
        yield test_client
