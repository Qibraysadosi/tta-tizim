"""Migrations must build exactly the schema that the models describe, and must be reversible."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

import app.models  # noqa: F401
from app.db.base import Base

BACKEND = Path(__file__).resolve().parents[1]
FIRST_SCHEMA = "612580c2ae3a1089b7115b2044e72f28b51510f7a48faf7ff59d2aa25a5f30bb"


def _config(url: str) -> Config:
    config = Config(BACKEND / "alembic.ini")
    config.attributes["url"] = url
    config.attributes["configure_logger"] = False
    return config


def _roundtrip(url: str) -> None:
    config = _config(url)
    engine = create_engine(url)
    Base.metadata.drop_all(engine)
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE IF EXISTS alembic_version")

    command.upgrade(config, "head")
    command.check(config)  # raises when models and migrations differ
    assert set(inspect(engine).get_table_names()) == {*Base.metadata.tables, "alembic_version"}

    command.downgrade(config, "base")
    assert set(inspect(engine).get_table_names()) == {"alembic_version"}
    engine.dispose()


def test_first_migration_is_not_edited_any_more() -> None:
    """An installed database never runs it again: a change in it would reach nobody, and nothing would say so.
    Whoever changes the models adds a new file: `alembic revision --autogenerate --rev-id 0002`."""
    first = BACKEND / "app" / "db" / "migrations" / "versions" / "0001_initial_schema.py"
    assert hashlib.sha256(first.read_bytes()).hexdigest() == FIRST_SCHEMA


def test_sqlite_roundtrip(tmp_path: Path) -> None:
    _roundtrip(f"sqlite:///{tmp_path / 'migrations.sqlite3'}")


@pytest.mark.postgres
@pytest.mark.skipif("TEST_POSTGRES_URL" not in os.environ, reason="TEST_POSTGRES_URL is not set")
def test_postgres_roundtrip() -> None:
    _roundtrip(os.environ["TEST_POSTGRES_URL"])
