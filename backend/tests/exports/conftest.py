"""Fixtures of the export tests: the small training centre, and documents opened again after writing."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from tests.exports.world import World, build_world


@pytest.fixture
def world(db: Session) -> World:
    return build_world(db)
