"""Files that wait for their import must not stop the rest of the panel (TZ 4.9)."""

from __future__ import annotations

import threading

import anyio
import pytest
from anyio import to_thread
from sqlalchemy.orm import Session, sessionmaker

from app.api.routes import imports
from app.services.importers import service


def test_waiting_imports_take_no_threads(
    session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    done: list[int] = []
    may_finish = threading.Event()

    def slow_import(_sessions: sessionmaker[Session], batch_id: int) -> None:
        may_finish.wait(20)
        done.append(batch_id)

    monkeypatch.setattr(service, "run_batch", slow_import)

    async def upload_many() -> None:
        async with anyio.create_task_group() as group:
            for batch_id in range(100):
                group.start_soon(imports._run_in_turn, session_factory, batch_id)
            await anyio.sleep(0.1)
            assert done == []
            assert to_thread.current_default_thread_limiter().borrowed_tokens == 0
            may_finish.set()

    anyio.run(upload_many)
    assert done == list(range(100))  # in the order of the uploads
