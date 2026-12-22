"""Migrations must build exactly the schema that the models describe, and must be reversible."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

import app.models  # noqa: F401
from app.db.base import Base

BACKEND = Path(__file__).resolve().parents[1]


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


def test_sqlite_roundtrip(tmp_path: Path) -> None:
    _roundtrip(f"sqlite:///{tmp_path / 'migrations.sqlite3'}")


@pytest.mark.postgres
@pytest.mark.skipif("TEST_POSTGRES_URL" not in os.environ, reason="TEST_POSTGRES_URL is not set")
def test_postgres_roundtrip() -> None:
    _roundtrip(os.environ["TEST_POSTGRES_URL"])
