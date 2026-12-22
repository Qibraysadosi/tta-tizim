"""Drives imports in tests the way the API does: every step in a transaction of its own."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.models import ImportBatch
from app.models.enums import ImportStatus
from app.services.importers import service


class Imports:
    def __init__(self, session_factory: sessionmaker[Session], uploads: Path) -> None:
        self.session_factory = session_factory
        self.uploads = uploads

    def upload(self, content: bytes, name: str = "jadval.xlsx", **options: Any) -> service.Upload:
        with self.session_factory() as db:
            upload = service.create_batch(db, io.BytesIO(content), name, **options)
            db.commit()
            return upload

    def agree(self, batch: ImportBatch, **changes: Any) -> ImportBatch:
        """Answer the column wizard with its own suggestions, except for `changes`."""
        with self.session_factory() as db:
            answer = service.preview(db, batch.id).suggested_answer()
            batch = service.submit_mapping(db, batch.id, answer.model_copy(update=changes))
            db.commit()
            return batch

    def run(self, batch: ImportBatch) -> ImportBatch:
        """Do the background job and return the batch as it is stored afterwards."""
        service.run_batch(self.session_factory, batch.id)
        return self.stored(batch.id)

    def stored(self, batch_id: int) -> ImportBatch:
        with self.session_factory() as db:
            return service.get_batch(db, batch_id)

    def load(self, content: bytes, **changes: Any) -> ImportBatch:
        """From the file to the finished batch; the file counts as new even if it was imported before."""
        batch = self.upload(content, force=True).batch
        if batch.status == ImportStatus.NEEDS_MAPPING:
            batch = self.agree(batch, **changes)
        return self.run(batch)

    def files(self) -> list[Path]:
        return list(self.uploads.glob("*"))


@pytest.fixture
def imports(session_factory: sessionmaker[Session], data_dir: Path) -> Imports:
    return Imports(session_factory, data_dir / "uploads")
