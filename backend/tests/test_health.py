from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app import __version__
from app.models import ImportBatch
from app.models.enums import ImportKind, ImportStatus


def test_health_reports_version(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}


def test_restart_ends_interrupted_imports(session_factory: sessionmaker[Session], client: TestClient) -> None:
    with session_factory() as db:
        batch = ImportBatch(
            kind=ImportKind.SHEET, status=ImportStatus.RUNNING, file_name="a.xlsx", sha256="0"
        )
        db.add(batch)
        db.commit()
        assert isinstance(client.app, FastAPI)
        with TestClient(client.app):  # the next start of the same installation
            pass
        db.refresh(batch)
        assert (batch.status, batch.summary["code"]) == (ImportStatus.FAILED, "interrupted")
