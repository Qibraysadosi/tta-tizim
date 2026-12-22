"""Shared fixtures: a fresh in-memory SQLite per test, or PostgreSQL when TEST_POSTGRES_URL is set."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["ENVIRONMENT"] = "test"
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-for-hs256")
os.environ["COOKIE_SECURE"] = "false"

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db, get_sessionmaker
from app.main import create_app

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

    def _get_db() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_sessionmaker] = lambda: session_factory
    with TestClient(app) as test_client:
        yield test_client
