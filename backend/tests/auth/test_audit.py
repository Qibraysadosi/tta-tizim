"""The audit trail: what is written down and how it is read."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from pydantic_core import PydanticSerializationError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AuditLog, User
from app.models.enums import Role
from app.services import audit
from tests.auth.conftest import AddUser, Clock, Trail
from tests.auth.helpers import bearer

# --- Writing ------------------------------------------------------------------------------------------


def test_record(
    db: Session, add_user: AddUser, trail: Trail, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "trusted_proxy_count", 1)
    user = add_user()
    headers = [(b"x-forwarded-for", b"203.0.113.7")]
    request = Request({"type": "http", "headers": headers, "client": ("10.0.0.2", 1)})
    audit.record(
        db,
        "export",
        user=user,
        request=request,
        object_type="report",
        object_id=12,
        first_day=date(2026, 8, 1),
        role=Role.RAHBAR,
        rows=3,
    )
    db.commit()
    [line] = trail()
    assert (line.at, line.user_id, line.action) == (clock.now, user.id, "export")
    assert (line.object_type, line.object_id, line.ip) == ("report", "12", "203.0.113.7")
    assert line.detail == {"first_day": "2026-08-01", "role": "rahbar", "rows": 3}


def test_record_belongs_to_the_callers_transaction(db: Session, trail: Trail) -> None:
    audit.record(db, "export")
    db.rollback()
    assert trail() == []


@pytest.mark.parametrize(
    ("text", "stored"),
    [
        ("+998001234567", "***"),
        ("998001234567", "***"),
        ("001234567", "***"),
        ("00 123 45 67", "***"),
        ("(00) 123-45-67", "(***"),
        ("+998 (00) 123-45-67", "***"),
        ("+7 000 123 45 67", "***"),
        ("00.123.45.67", "***"),
        ("00/123/45/67", "***"),
        ("+998 00 123–45–67", "***"),  # en dash
        ("998 00 123\u201145\u201167", "***"),  # non-breaking hyphen
        ("Aziza 00 123 45 67, Bobur 998001234568", "Aziza ***, Bobur ***"),
        # Not phone numbers:
        ("2026-08-01 2026-08-31", "2026-08-01 2026-08-31"),
        ("2026-12-22 10:30:00", "2026-12-22 10:30:00"),
        ("22.12.2026 10:30", "22.12.2026 10:30"),
        ("01.08.2026–31.08.2026", "01.08.2026–31.08.2026"),
        ("01/08/2026 - 31/08/2026", "01/08/2026 - 31/08/2026"),
        ("lidlar_2026-08-01_2026-08-31.xlsx", "lidlar_2026-08-01_2026-08-31.xlsx"),
        ("-1001234567890", "-1001234567890"),  # id of a Telegram channel
        ("120 soat, 45 kishi", "120 soat, 45 kishi"),
    ],
)
def test_phone_numbers_are_masked(db: Session, text: str, stored: str) -> None:
    entry = audit.record(db, "export", q=text, filters={"names": [text, 5, None]})
    assert entry.detail == {"q": stored, "filters": {"names": [stored, 5, None]}}


def test_database_rows_do_not_get_into_the_trail(db: Session, add_user: AddUser) -> None:
    """All their columns would, the password hash included."""
    with pytest.raises(PydanticSerializationError):
        audit.record(db, "export", target=add_user())


# --- Reading ------------------------------------------------------------------------------------------


@pytest.fixture
def admin(add_user: AddUser) -> User:
    return add_user(Role.ADMIN, "admin", full_name="Bosh Admin")


def log(db: Session, moment: datetime, action: str = "export", user: User | None = None) -> int:
    line = AuditLog(at=moment, action=action, user_id=user.id if user else None, detail={})
    db.add(line)
    db.commit()
    return line.id


def read(client: TestClient, admin: User, **params: Any) -> Any:
    response = client.get("/api/audit", params=params, headers=bearer(admin))
    assert response.status_code == 200, response.text
    return response.json()


def ids(page: Any) -> list[int]:
    return [item["id"] for item in page["items"]]


def test_newest_first_with_names(client: TestClient, db: Session, admin: User) -> None:
    older = log(db, datetime(2026, 12, 20, 10, tzinfo=UTC), "login", admin)
    newer = log(db, datetime(2026, 12, 21, 10, tzinfo=UTC), "login_failed")
    page = read(client, admin)
    assert ids(page) == [newer, older]
    assert (page["total"], page["page"], page["page_size"]) == (2, 1, 50)
    assert page["items"][1] == {
        "id": older,
        "at": "2026-12-20T10:00:00Z",
        "user_id": admin.id,
        "user_name": "Bosh Admin",
        "action": "login",
        "object_type": None,
        "object_id": None,
        "ip": None,
        "detail": {},
    }
    assert (page["items"][0]["user_id"], page["items"][0]["user_name"]) == (None, None)


def test_pages(client: TestClient, db: Session, admin: User) -> None:
    lines = [log(db, datetime(2026, 12, 20, hour, tzinfo=UTC)) for hour in range(5)]
    first, last = read(client, admin, page_size=2), read(client, admin, page_size=2, page=3)
    assert (ids(first), first["total"]) == ([lines[4], lines[3]], 5)
    assert (ids(last), last["total"], last["page"], last["page_size"]) == ([lines[0]], 5, 3, 2)
    assert (ids(read(client, admin, page=9)), read(client, admin, page=9)["total"]) == ([], 5)


def test_filters(client: TestClient, db: Session, admin: User, add_user: AddUser) -> None:
    other = add_user(Role.RAHBAR, "rahbar")
    moment = datetime(2026, 12, 20, 10, tzinfo=UTC)
    a = log(db, moment, "login", admin)
    b = log(db, moment, "export", other)
    c = log(db, moment, "login", other)
    assert ids(read(client, admin, action="login")) == [c, a]
    assert ids(read(client, admin, user_id=other.id)) == [c, b]
    assert ids(read(client, admin, user_id=other.id, action="login")) == [c]
    assert read(client, admin, action="boshqa") == {"items": [], "total": 0, "page": 1, "page_size": 50}


def test_period_is_in_tashkent_days(client: TestClient, db: Session, admin: User) -> None:
    before = log(db, datetime(2026, 12, 20, 18, 59, 59, tzinfo=UTC))  # 23:59:59 on the 20th in Tashkent
    first = log(db, datetime(2026, 12, 20, 19, 0, tzinfo=UTC))  # midnight: the 21st has begun
    last = log(db, datetime(2026, 12, 22, 18, 59, 59, tzinfo=UTC))
    after = log(db, datetime(2026, 12, 22, 19, 0, tzinfo=UTC))
    assert ids(read(client, admin, **{"from": "2026-12-21", "to": "2026-12-22"})) == [last, first]
    assert ids(read(client, admin, **{"from": "2026-12-21"})) == [after, last, first]
    assert ids(read(client, admin, to="2026-12-22")) == [last, first, before]
    assert ids(read(client, admin, **{"from": "2026-12-22", "to": "2026-12-21"})) == []


@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"page": 10**18},
        {"page_size": 201},
        {"user_id": 10**20},
        {"from": "kecha"},
        {"from": "0001-01-01"},
        {"to": "9999-12-31"},
        {"action": "a\x00"},
        {"action": "a" * 61},
    ],
)
def test_absurd_parameters_are_refused(client: TestClient, admin: User, params: dict[str, Any]) -> None:
    response = client.get("/api/audit", params=params, headers=bearer(admin))
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", *params]
