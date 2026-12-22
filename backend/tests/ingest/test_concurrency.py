"""Requests at the same moment, and requests during an import: nobody gets a 500 and nothing is lost."""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

from app.db.base import Base
from app.db.session import build_engine
from app.models import ApiToken, Lead
from app.models.enums import ImportStatus
from app.services import ingest
from app.services.importers import service as imports
from tests.auth.helpers import error_of
from tests.conftest import POSTGRES_URL
from tests.importers.conftest import Imports
from tests.ingest.conftest import EVENT, LEAD, Bot, counts
from tests.ingest.test_recalculation import assert_up_to_date
from tests.leads.exports import CHANNEL_ID, Channel, card, encode

BUSY = (503, "busy", {"retry_after_seconds": ingest.RETRY_AFTER})


@pytest.fixture
def engine(engine: Engine, tmp_path: Path) -> Iterator[Engine]:
    """A database with several connections; the one in memory that all other tests use has a single one."""
    if POSTGRES_URL:
        yield engine
        return
    with_file = build_engine(f"sqlite:///{tmp_path / 'panel.sqlite3'}")
    Base.metadata.create_all(with_file)
    yield with_file
    with_file.dispose()


def stored(db: Session) -> list[str]:
    db.expire_all()
    return list(db.scalars(select(Lead.external_id).order_by(Lead.external_id)))


def own_lead(number: int) -> dict[str, Any]:
    return LEAD | {"external_id": f"tg:kanal:{number}"}


def test_requests_at_the_same_moment(bot: Bot, db: Session) -> None:
    """Everybody sends one lead of all, one of their own and an event."""
    start = threading.Barrier(8)

    def send(number: int) -> list[Any]:
        start.wait()
        return [bot.leads(LEAD, own_lead(number)), bot.events(EVENT, EVENT | {"external_id": f"e:{number}"})]

    with ThreadPoolExecutor(8) as pool:
        answers = [counts(answer) for pair in pool.map(send, range(8)) for answer in pair]
    leads, events = answers[::2], answers[1::2]
    assert [sum(column) for column in zip(*leads, strict=True)] == [9, 7, 0]
    assert [sum(column) for column in zip(*events, strict=True)] == [9, 7, 0]
    assert len(stored(db)) == 9
    assert_up_to_date(db)


def test_requests_during_a_real_import(
    bot: Bot, db: Session, session_factory: sessionmaker[Session], data_dir: Path
) -> None:
    """The same posts arrive in the export and from the bot."""
    chat = Channel()
    for number in range(150):
        chat.post(number, number, card(number=number))
    files = Imports(session_factory, data_dir / "uploads")
    batch = files.upload(encode(chat)).batch
    job = threading.Thread(target=imports.run_batch, args=(session_factory, batch.id))
    job.start()
    for number in range(0, 300, 10):
        lead = LEAD | {"external_id": f"tg:-100{CHANNEL_ID}:{number}", "raw_text": card(number=number)}
        assert sum(counts(bot.leads(lead))[:2]) == 1
    job.join(timeout=60)
    assert files.stored(batch.id).status == ImportStatus.DONE
    assert len(stored(db)) == 150 + 15
    assert_up_to_date(db)


def test_request_waits_for_an_import(bot: Bot, db: Session, engine: Engine) -> None:
    with ThreadPoolExecutor(1) as pool:
        with imports._one_at_a_time:
            waiting = pool.submit(bot.leads, LEAD)
            with pytest.raises(TimeoutError):
                waiting.result(timeout=0.3)
            assert stored(db) == []
            db.rollback()
            if isinstance(engine.pool, QueuePool):  # it keeps no connection that others may need
                pool_of_connections = engine.pool
                wait_until(lambda: pool_of_connections.checkedout() == 0)
        assert counts(waiting.result(timeout=10)) == (1, 0, 0)


def test_long_import_puts_the_request_off(bot: Bot, db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ingest, "MAX_WAIT", 0.05)
    with imports._one_at_a_time:
        for response in (bot.leads(LEAD), bot.events(EVENT)):
            assert error_of(response) == BUSY
            assert response.headers["retry-after"] == str(ingest.RETRY_AFTER)
        assert stored(db) == []
        assert db.scalar(select(ApiToken.last_used_at)) is None
        db.rollback()
    assert counts(bot.leads(LEAD)) == (1, 0, 0)


def test_only_some_requests_may_wait(bot: Bot, monkeypatch: pytest.MonkeyPatch) -> None:
    """Otherwise a bot that sends its whole queue at once would stop the pages of the panel."""
    monkeypatch.setattr(ingest, "_waiting", threading.BoundedSemaphore(2))
    with ThreadPoolExecutor(3) as pool:
        with imports._one_at_a_time:
            requests = [pool.submit(bot.leads, own_lead(number)) for number in range(3)]
            refused = next(request for request in iter_done(requests))
            assert error_of(refused.result()) == BUSY
        others = [request for request in requests if request is not refused]
        assert [counts(request.result(timeout=10)) for request in others] == [(1, 0, 0)] * 2


def wait_until(condition: Callable[[], bool], seconds: float = 10) -> None:
    """A slow machine may need a while to get there; fails only when it never does."""
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline
        time.sleep(0.01)


def iter_done(requests: list[Any]) -> Iterator[Any]:
    """Finished requests, as soon as there are any."""
    while True:
        yield from (request for request in requests if request.done())


@pytest.mark.parametrize("step", ["rebuild_daily", "load_dictionaries"])
def test_trouble_with_the_database(
    bot: Bot, db: Session, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, step: str
) -> None:
    """For example a lock that another program holds for too long, or a restart of the database."""

    def fail(*_args: object) -> None:
        raise OperationalError("SELECT 'Dilnoza'", {}, ConnectionResetError("Dilnoza"))

    with monkeypatch.context() as broken:
        broken.setattr(ingest, step, fail)
        assert error_of(bot.leads(LEAD)) == BUSY
    assert "Ingest request put off: ConnectionResetError" in caplog.text
    assert "Dilnoza" not in caplog.text
    assert stored(db) == []
    db.rollback()
    assert counts(bot.leads(LEAD)) == (1, 0, 0)


def test_mistake_in_the_program_stores_nothing_and_blocks_nobody(
    bot: Bot, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_args: object, **_kwargs: object) -> None:
        raise ZeroDivisionError

    with monkeypatch.context() as broken:
        broken.setattr(ingest, "recompute_matches", fail)
        with pytest.raises(ZeroDivisionError):
            bot.leads(LEAD)
    assert stored(db) == []
    db.rollback()
    assert counts(bot.leads(LEAD)) == (1, 0, 0)


@pytest.mark.postgres
@pytest.mark.skipif("TEST_POSTGRES_URL" not in os.environ, reason="TEST_POSTGRES_URL is not set")
def test_import_in_another_process(
    bot: Bot, session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ingest, "MAX_WAIT", 1)
    with session_factory() as other:
        other.execute(select(func.pg_advisory_xact_lock(imports.DATABASE_LOCK)))
        assert error_of(bot.leads(LEAD)) == BUSY
    assert counts(bot.leads(LEAD)) == (1, 0, 0)
