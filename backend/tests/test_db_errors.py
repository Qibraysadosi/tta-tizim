"""What a failed statement may tell the log (TZ 4.12)."""

from __future__ import annotations

import traceback

import pytest
from sqlalchemy import Engine, insert
from sqlalchemy.exc import IntegrityError

from app.db.session import build_engine
from app.models import User
from tests.conftest import POSTGRES_URL


@pytest.mark.postgres
@pytest.mark.skipif(not POSTGRES_URL, reason="only PostgreSQL quotes the row it refuses")
@pytest.mark.parametrize("login", [None, "aziza"], ids=["incomplete", "taken"])
def test_refused_row_does_not_reach_the_log(engine: Engine, login: str | None) -> None:
    person = {"full_name": "Dilnoza Karimova", "login": "aziza", "role": "admin"}
    with engine.begin() as connection:
        connection.execute(insert(User).values(person))
    panel = build_engine(POSTGRES_URL or "")
    with pytest.raises(IntegrityError) as refusal, panel.begin() as connection:
        connection.execute(insert(User).values(person | {"login": login}))
    panel.dispose()
    logged = "".join(traceback.format_exception(refusal.value))
    assert "violates" in logged
    for secret in ("Karimova", "aziza", "DETAIL"):
        assert secret not in logged
