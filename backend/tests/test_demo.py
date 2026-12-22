"""`python -m app.cli demo` fills an empty panel through the real importers, and only an empty one."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app import cli
from app.models import (
    AdSpend,
    Attendance,
    ImportBatch,
    Lead,
    Match,
    Operator,
    SheetEnrollment,
    User,
    VoucherCitizen,
)
from app.models.enums import ImportKind, ImportStatus
from tests.auth.helpers import sign_in

PASSWORD = "demo-sinov-2026"


@pytest.fixture(autouse=True)
def test_database(session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.db.session.get_sessionmaker", lambda: session_factory)
    monkeypatch.setattr(cli, "get_sessionmaker", lambda: session_factory)


def test_fills_an_empty_panel(
    db: Session, client: TestClient, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "fayllar"
    assert cli.main(["demo", "--password", PASSWORD, "--folder", str(folder), "--leads", "150"]) == 0
    assert PASSWORD in capsys.readouterr().out

    batches = db.scalars(select(ImportBatch).order_by(ImportBatch.id)).all()
    assert {batch.status for batch in batches} == {ImportStatus.DONE}
    assert {batch.kind for batch in batches} == set(ImportKind)
    assert sorted(path.name for path in folder.iterdir()) == sorted(batch.file_name for batch in batches)
    for model in (Lead, SheetEnrollment, VoucherCitizen, Attendance, AdSpend, Match):
        assert db.scalar(select(func.count()).select_from(model)), model.__name__
    # The operators are known, so their calls are not "unknown".
    assert db.scalar(select(func.count()).where(Lead.responder_id.is_not(None)))

    for login in ("admin", "rahbar", "operator"):
        assert sign_in(client, login, PASSWORD).json()["user"]["role"] == login
    linked = db.scalar(select(Operator.display_name).join(User, User.operator_id == Operator.id))
    assert linked == "Aziza"


def test_a_panel_in_use_is_left_alone(
    db: Session, data_dir: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db.add(
        ImportBatch(kind=ImportKind.SHEET, status=ImportStatus.DONE, file_name="a", file_size=1, sha256="0")
    )
    db.commit()
    assert cli.main(["demo", "--folder", str(tmp_path / "fayllar")]) == 1
    assert capsys.readouterr().err == "Xato: bazada ma'lumot bor. Demo faqat bo'sh bazaga yuklanadi.\n"
    assert not (tmp_path / "fayllar").exists()
    assert db.scalar(select(func.count()).select_from(User)) == 0


def test_the_password_is_made_up_when_it_is_not_given(
    client: TestClient, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["demo", "--folder", str(tmp_path / "fayllar"), "--leads", "60"]) == 0
    match = re.search(r"paroli: ((?:[a-z2-9]{4}-){3}[a-z2-9]{4})$", capsys.readouterr().out, re.MULTILINE)
    assert match
    assert sign_in(client, "admin", match[1]).status_code == 200
