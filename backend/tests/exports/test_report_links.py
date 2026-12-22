"""Links that open one document without a session, for the downloads of the Mini App (TZ 4.16)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import permissions, security
from app.core.permissions import Permission
from app.core.security import TokenKind, create_token
from app.models import AuditLog, ReportFile, User
from app.models.enums import ReportKind, Role
from tests.auth.helpers import bearer, error_of
from tests.factories import make_user

CONTENT = b"%PDF-1.4 sinov hisoboti"
NAME = "Kunlik xulosa 07.12.2026.pdf"
EXPIRED: tuple[int, str, dict[str, Any]] = (410, "link_expired", {})

MakeReport = Callable[..., ReportFile]


@pytest.fixture
def rahbar(db: Session) -> User:
    user = make_user(db, Role.RAHBAR)
    db.commit()
    return user


@pytest.fixture
def make_report(db: Session, data_dir: Path) -> MakeReport:
    """A finished document, as `storage.store` leaves it."""

    def make(letter: str = "a", *, full_phones: bool = False, content: bytes = CONTENT) -> ReportFile:
        row = ReportFile(
            kind=ReportKind.DAILY_PDF,
            params={"order": {}, "full_phones": full_phones},
            file_name=NAME,
            stored_name=letter * 32,
            file_size=len(content),
        )
        folder = data_dir / "reports"
        folder.mkdir(exist_ok=True)
        (folder / row.stored_name).write_bytes(content)
        db.add(row)
        db.commit()
        return row

    return make


def ask_for_link(client: TestClient, user: User, report_id: int) -> Any:
    return client.post(f"/api/reports/{report_id}/link", headers=bearer(user))


def link_to(client: TestClient, user: User, report: ReportFile) -> str:
    response = ask_for_link(client, user, report.id)
    assert response.status_code == 200, response.text
    path: str = response.json()["path"]
    return path


def downloads(db: Session) -> list[tuple[int | None, str | None]]:
    """(user, report) of every download in the trail."""
    query = select(AuditLog).where(AuditLog.action == "report_downloaded").order_by(AuditLog.id)
    return [(line.user_id, line.object_id) for line in db.scalars(query)]


def test_the_link_opens_the_file_without_a_session(
    client: TestClient, db: Session, rahbar: User, make_report: MakeReport
) -> None:
    report = make_report()
    answer = ask_for_link(client, rahbar, report.id)
    assert answer.json()["expires_in"] == 300
    assert answer.headers["cache-control"] == "no-store"
    path = answer.json()["path"]
    assert path.startswith("/api/reports/link/")
    assert downloads(db) == []  # asking is not downloading

    client.cookies.clear()
    response = client.get(path)
    assert (response.status_code, response.content) == (200, CONTENT)
    headers = response.headers
    assert headers["content-type"] == "application/pdf"
    assert headers["content-disposition"].startswith(f'attachment; filename="{NAME}"; ')
    assert headers["content-length"] == str(len(CONTENT))
    assert headers["cache-control"] == "no-store"
    # https://core.telegram.org/bots/webapps#downloadfileparams (checked 2026-12-22)
    assert headers["access-control-allow-origin"] == "https://web.telegram.org"
    assert "set-cookie" not in headers
    assert downloads(db) == [(rahbar.id, str(report.id))]


def test_a_program_may_come_back_while_the_link_works(
    client: TestClient, db: Session, rahbar: User, make_report: MakeReport
) -> None:
    """It may look at the size first and take the rest after a break. A download is what gives content."""
    path = link_to(client, rahbar, make_report())
    size = client.head(path)
    assert (size.status_code, size.content) == (200, b"")
    assert size.headers["content-length"] == str(len(CONTENT))
    assert downloads(db) == []

    assert client.get(path, headers={"Range": "bytes=0-3"}).content == CONTENT[:4]
    rest = client.get(path, headers={"Range": "bytes=4-"})
    assert (rest.status_code, rest.content) == (206, CONTENT[4:])
    assert len(downloads(db)) == 2


@pytest.mark.parametrize(("age", "works"), [(240, True), (301, False)])
def test_it_works_for_five_minutes(
    client: TestClient,
    db: Session,
    rahbar: User,
    make_report: MakeReport,
    monkeypatch: pytest.MonkeyPatch,
    age: int,
    works: bool,
) -> None:
    report = make_report()
    with monkeypatch.context() as patch:
        patch.setattr(security, "utc_now", lambda: datetime.now(UTC) - timedelta(seconds=age))
        token = create_token(TokenKind.REPORT_LINK, rahbar.id, 0, report_id=report.id)
    response = client.get(f"/api/reports/link/{token}")
    if works:
        assert response.content == CONTENT
        return
    assert error_of(response) == EXPIRED
    assert "access-control-allow-origin" not in response.headers
    assert downloads(db) == []


def test_only_our_own_unchanged_link_works(
    client: TestClient, db: Session, rahbar: User, make_report: MakeReport, monkeypatch: pytest.MonkeyPatch
) -> None:
    report, other = make_report(), make_report("b", content=b"%PDF-1.4 boshqa")
    token = link_to(client, rahbar, report).rpartition("/")[2]
    head, body, signature = token.split(".")
    another_body = create_token(TokenKind.REPORT_LINK, rahbar.id, 0, report_id=other.id).split(".")[1]
    with monkeypatch.context() as patch:
        patch.setattr(security, "_secret", lambda: "boshqa-serverning-kaliti-" * 3)
        foreign = create_token(TokenKind.REPORT_LINK, rahbar.id, 0, report_id=report.id)
    refused = [
        f"{head}.{another_body}.{signature}",  # another report with the old signature
        f"{head}.{body}.{signature[::-1]}",
        f"{head}.{body}.",
        foreign,
        create_token(TokenKind.ACCESS, rahbar.id, 0),  # a session is not a link
        create_token(TokenKind.ACCESS, rahbar.id, 0, report_id=report.id),
        create_token(TokenKind.REPORT_LINK, rahbar.id, 0),  # a link to nothing
        "x",
        "%00",
        "a" * 5000,
    ]
    for altered in refused:
        assert error_of(client.get(f"/api/reports/link/{altered}")) == EXPIRED, altered[:80]
    assert downloads(db) == []
    # Nor is a link a session.
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get(f"/api/reports/{report.id}/file", headers=headers).status_code == 401


def test_it_ends_with_the_rights_of_its_user(
    client: TestClient, db: Session, rahbar: User, make_report: MakeReport, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = link_to(client, rahbar, make_report())
    assert client.get(path).status_code == 200

    with monkeypatch.context() as patch:
        patch.setitem(permissions.ROLE_PERMISSIONS, Role.RAHBAR, frozenset({Permission.ALL_VIEW}))
        assert error_of(client.get(path)) == (403, "forbidden", {})
    rahbar.is_active = False
    db.commit()
    assert error_of(client.get(path)) == EXPIRED
    rahbar.is_active, rahbar.token_version = True, 1  # a new password, or "sign out everywhere"
    db.commit()
    assert error_of(client.get(path)) == EXPIRED
    assert len(downloads(db)) == 1


def test_full_phone_numbers_need_their_permission(
    client: TestClient, db: Session, rahbar: User, make_report: MakeReport, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Neither a new link to such a file nor one that was made while the permission was still there."""
    masked, full = make_report("a"), make_report("b", full_phones=True)
    path = link_to(client, rahbar, full)
    allowed = permissions.ROLE_PERMISSIONS[Role.RAHBAR] - {Permission.PHONES_VIEW}
    monkeypatch.setitem(permissions.ROLE_PERMISSIONS, Role.RAHBAR, allowed)
    assert error_of(client.get(path)) == (403, "forbidden", {})
    assert error_of(ask_for_link(client, rahbar, full.id)) == (403, "forbidden", {})
    assert downloads(db) == []
    assert client.get(link_to(client, rahbar, masked)).status_code == 200


def test_a_report_that_is_gone(
    client: TestClient, db: Session, rahbar: User, make_report: MakeReport, data_dir: Path
) -> None:
    admin = make_user(db, Role.ADMIN, login="administrator")
    report, lost = make_report("a"), make_report("b")
    paths = [link_to(client, rahbar, row) for row in (report, lost)]
    assert client.delete(f"/api/reports/{report.id}", headers=bearer(admin)).status_code == 204
    (data_dir / "reports" / lost.stored_name).unlink()
    assert [error_of(client.get(path)) for path in paths] == [
        (404, "report_not_found", {}),
        (404, "report_file_missing", {}),
    ]
    assert error_of(ask_for_link(client, rahbar, report.id)) == (404, "report_not_found", {})
    assert error_of(ask_for_link(client, rahbar, lost.id)) == (404, "report_file_missing", {})
