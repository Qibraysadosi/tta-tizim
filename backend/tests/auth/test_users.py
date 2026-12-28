"""User management: /api/users and the rules behind it."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.models import Operator, User
from app.models.enums import Role
from app.schemas.users import UserCreate, UserUpdate
from app.services.users import create_user, update_user
from tests.auth.conftest import AddUser, Trail
from tests.auth.helpers import PASSWORD, bearer, error_of, sign_in


class Panel:
    """/api/users as one signed-in admin sees it."""

    def __init__(self, client: TestClient, admin: User) -> None:
        self.client = client
        self.admin = admin
        self.headers = bearer(admin)

    def users(self) -> Any:
        return self.client.get("/api/users", headers=self.headers)

    def create(self, **body: Any) -> Any:
        body = {"full_name": "Bekzod Sinov", "login": "bekzod", "role": "rahbar", "password": PASSWORD} | body
        return self.client.post("/api/users", json=body, headers=self.headers)

    def change(self, user: User | int, **body: Any) -> Any:
        user_id = user if isinstance(user, int) else user.id
        return self.client.patch(f"/api/users/{user_id}", json=body, headers=self.headers)


@pytest.fixture
def panel(client: TestClient, add_user: AddUser) -> Panel:
    return Panel(client, add_user(Role.ADMIN, "admin"))


@pytest.fixture
def operator(db: Session) -> Operator:
    operator = Operator(display_name="Aziza")
    db.add(operator)
    db.commit()
    return operator


# --- List and creation --------------------------------------------------------------------------------


def test_list(panel: Panel, add_user: AddUser) -> None:
    add_user(login="zafar", full_name="A Zafar", is_active=False)
    add_user(Role.OPERATOR, login="bobur", full_name="Bobur", telegram_id=1002)
    response = panel.users()
    assert response.status_code == 200
    assert [user["login"] for user in response.json()] == ["bobur", "admin", "zafar"]  # inactive ones last
    first = response.json()[0]
    assert set(first) == {
        "id",
        "full_name",
        "login",
        "role",
        "operator_id",
        "telegram_id",
        "is_active",
        "last_login_at",
        "created_at",
    }
    assert (first["role"], first["telegram_id"], first["is_active"]) == ("operator", 1002, True)


def test_create(panel: Panel, operator: Operator, trail: Trail) -> None:
    response = panel.create(
        full_name="  Bekzod Sinov ",
        login=" Bekzod ",
        role="operator",
        operator_id=operator.id,
        telegram_id=77,
    )
    assert response.status_code == 201
    created = response.json()
    assert (created["full_name"], created["login"], created["role"]) == ("Bekzod Sinov", "bekzod", "operator")
    assert (created["operator_id"], created["telegram_id"]) == (operator.id, 77)
    assert (created["is_active"], created["last_login_at"]) == (True, None)
    assert "password" not in response.text
    [line] = trail()
    assert (line.action, line.user_id, line.object_type) == ("user_created", panel.admin.id, "user")
    assert (line.object_id, line.ip) == (str(created["id"]), "testclient")
    assert line.detail == {"login": "bekzod", "role": "operator"}
    assert sign_in(panel.client, "bekzod").json()["user"]["operator_id"] == operator.id


def test_create_telegram_only_account(panel: Panel) -> None:
    created = panel.create(password=None, telegram_id=77)
    assert created.status_code == 201
    assert sign_in(panel.client, "bekzod", "").status_code == 401


def test_create_inactive_account(panel: Panel) -> None:
    assert panel.create(is_active=False).json()["is_active"] is False
    assert sign_in(panel.client, "bekzod").status_code == 401


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({"login": "Admin"}, (409, "login_taken", {})),
        ({"password": "qisqa"}, (400, "password_too_short", {"min_length": 8})),
        ({"login": "bekzod99", "password": "Bekzod99"}, (400, "password_equals_login", {})),
        ({"password": None}, (400, "password_required", {})),
        ({"role": "operator"}, (400, "operator_required", {})),
        ({"role": "operator", "operator_id": 999}, (400, "operator_not_found", {})),
        ({"role": "rahbar", "operator_id": 999}, (400, "operator_not_found", {})),
        ({"telegram_id": 1001}, (409, "telegram_id_taken", {})),
    ],
)
def test_create_refused(
    panel: Panel, db: Session, add_user: AddUser, body: dict[str, Any], expected: tuple[int, str, Any]
) -> None:
    add_user(login="egasi", telegram_id=1001)
    assert error_of(panel.create(**body)) == expected
    assert sorted(db.scalars(select(User.login))) == ["admin", "egasi"]


@pytest.mark.parametrize(
    "body",
    [
        {"login": "ab"},
        {"login": "a" * 65},
        {"login": "ikki so'z"},
        {"login": "азиза"},
        {"login": ""},
        {"full_name": "   "},
        {"full_name": "a\x00b"},
        {"full_name": "a" * 201},
        {"password": "x" * 201},
        {"role": "direktor"},
        {"telegram_id": 0},
        {"telegram_id": 2**52},
        {"operator_id": 2**31},
        {"isActive": False},
    ],
)
def test_create_validates_input(panel: Panel, body: dict[str, Any]) -> None:
    response = panel.create(**body)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", next(iter(body))]


# --- Changes ------------------------------------------------------------------------------------------


def test_change_only_what_is_sent(
    panel: Panel, db: Session, add_user: AddUser, operator: Operator, trail: Trail
) -> None:
    user = add_user(Role.OPERATOR, "bekzod", telegram_id=77)
    response = panel.change(user, full_name="Bekzod Yangi", operator_id=operator.id)
    assert response.status_code == 200
    changed = response.json()
    assert (changed["full_name"], changed["operator_id"]) == ("Bekzod Yangi", operator.id)
    assert (changed["login"], changed["role"], changed["telegram_id"]) == ("bekzod", "operator", 77)
    [line] = trail()
    assert (line.action, line.user_id, line.object_id) == ("user_updated", panel.admin.id, str(user.id))
    assert line.detail == {
        "changed": ["full_name", "operator_id"],
        "login": "bekzod",
        "role": "operator",
        "is_active": True,
    }
    db.refresh(user)
    assert user.token_version == 0  # nobody is signed out because of a new name


def test_null_removes_links_and_leaves_the_rest(panel: Panel, db: Session, add_user: AddUser) -> None:
    user = add_user(Role.OPERATOR, "bekzod", telegram_id=77)
    blank = dict.fromkeys(["full_name", "login", "password", "is_active"])
    response = panel.change(user, role="rahbar", telegram_id=None, operator_id=None, **blank)
    assert response.status_code == 200
    db.refresh(user)
    assert (user.role, user.telegram_id, user.operator_id) == ("rahbar", None, None)
    assert (user.login, user.is_active) == ("bekzod", True)
    assert sign_in(panel.client, "bekzod").status_code == 200


def test_unchanged_values_leave_no_trace(panel: Panel, add_user: AddUser, trail: Trail) -> None:
    user = add_user(Role.RAHBAR, "bekzod")
    same = {"login": "Bekzod", "role": "rahbar", "is_active": True, "telegram_id": None}
    assert panel.change(user, **same).status_code == 200
    assert panel.change(user).status_code == 200
    assert trail() == []


def test_misspelt_field_is_not_ignored(panel: Panel, db: Session, add_user: AddUser) -> None:
    """The answer would be 200, and the administrator would believe the account to be closed."""
    user = add_user(Role.RAHBAR, "bekzod")
    response = panel.change(user, isActive=False, full_name="Yangi Ism")
    assert response.status_code == 422
    [problem] = response.json()["detail"]
    assert (problem["type"], problem["loc"]) == ("extra_forbidden", ["body", "isActive"])
    db.refresh(user)
    assert (user.full_name, user.is_active) == ("Sinov Bekzod", True)


def test_somebody_can_always_open_an_account(panel: Panel, db: Session, add_user: AddUser) -> None:
    user = add_user(Role.RAHBAR, "bekzod", password=None, telegram_id=77)
    assert error_of(panel.change(user, telegram_id=None)) == (400, "password_required", {})
    db.refresh(user)
    assert user.telegram_id == 77
    assert panel.change(user, telegram_id=78).status_code == 200
    assert panel.change(user, telegram_id=None, password=PASSWORD).status_code == 200
    assert sign_in(panel.client, "bekzod").status_code == 200


def test_account_that_nobody_can_open_may_be_closed(panel: Panel, add_user: AddUser) -> None:
    user = add_user(Role.RAHBAR, "bekzod", password=None)
    assert panel.change(user, telegram_id=None, is_active=False).json()["is_active"] is False


def test_password_reset_signs_the_user_out(
    panel: Panel, db: Session, add_user: AddUser, trail: Trail
) -> None:
    user = add_user(Role.RAHBAR, "bekzod")
    headers = bearer(user)
    assert panel.change(user, password="yangi-parol-27").status_code == 200
    assert panel.client.get("/api/auth/me", headers=headers).status_code == 401
    assert sign_in(panel.client, "bekzod").status_code == 401
    assert sign_in(panel.client, "bekzod", "yangi-parol-27").status_code == 200
    [line] = trail("user_updated")
    assert line.detail["changed"] == ["password"]
    assert "yangi" not in str(line.detail)


def test_lost_phone_is_out_at_once(panel: Panel, db: Session, add_user: AddUser) -> None:
    """The Mini App would go on with its access token until that expires."""
    user = add_user(Role.RAHBAR, "bekzod")
    headers = bearer(user)
    assert panel.change(user, telegram_id=77).status_code == 200
    assert panel.client.get("/api/auth/me", headers=headers).status_code == 200  # a new link disturbs nobody
    for telegram_id in (78, None):  # another phone, then none
        db.refresh(user)
        headers = bearer(user)
        assert panel.change(user, telegram_id=telegram_id).status_code == 200
        assert panel.client.get("/api/auth/me", headers=headers).status_code == 401


def test_deactivation_ends_sessions_for_good(panel: Panel, db: Session, add_user: AddUser) -> None:
    user = add_user(Role.RAHBAR, "bekzod")
    headers = bearer(user)
    assert panel.change(user, is_active=False).json()["is_active"] is False
    assert panel.client.get("/api/auth/me", headers=headers).status_code == 401
    assert panel.change(user, is_active=True).json()["is_active"] is True
    assert panel.client.get("/api/auth/me", headers=headers).status_code == 401  # old tokens stay dead
    assert sign_in(panel.client, "bekzod").status_code == 200


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({"login": "ADMIN"}, (409, "login_taken", {})),
        ({"telegram_id": 1001}, (409, "telegram_id_taken", {})),
        ({"operator_id": None}, (400, "operator_required", {})),
        ({"operator_id": 999}, (400, "operator_not_found", {})),
        ({"password": "qisqa"}, (400, "password_too_short", {"min_length": 8})),
        ({"login": "yangi.login", "password": "yangi.login"}, (400, "password_equals_login", {})),
    ],
)
def test_change_refused(
    panel: Panel,
    db: Session,
    add_user: AddUser,
    trail: Trail,
    body: dict[str, Any],
    expected: tuple[int, str, Any],
) -> None:
    add_user(login="egasi", telegram_id=1001)
    user = add_user(Role.OPERATOR, "bekzod")
    before = (user.operator_id, user.password_hash)
    assert error_of(panel.change(user, full_name="Boshqa Ism", **body)) == expected
    db.refresh(user)
    assert (user.full_name, user.login) == ("Sinov Bekzod", "bekzod")  # all or nothing
    assert (user.operator_id, user.password_hash, user.token_version) == (*before, 0)
    assert trail() == []


def test_becoming_an_operator_needs_a_link(panel: Panel, add_user: AddUser, operator: Operator) -> None:
    user = add_user(Role.RAHBAR, "bekzod")
    assert error_of(panel.change(user, role="operator")) == (400, "operator_required", {})
    assert panel.change(user, role="operator", operator_id=operator.id).json()["role"] == "operator"


def test_account_that_lost_its_operator_can_still_be_edited(panel: Panel, add_user: AddUser) -> None:
    user = add_user(Role.OPERATOR, "bekzod", operator_id=None)
    assert panel.change(user, full_name="Yangi Ism").status_code == 200


def test_unknown_user(panel: Panel) -> None:
    assert error_of(panel.change(999, full_name="Hech kim")) == (404, "user_not_found", {})
    assert panel.change(2**31, full_name="Hech kim").status_code == 422
    assert panel.change(0, full_name="Hech kim").status_code == 422


def test_users_cannot_be_deleted(panel: Panel, add_user: AddUser) -> None:
    user = add_user(login="bekzod")
    assert panel.client.delete(f"/api/users/{user.id}", headers=panel.headers).status_code == 405


# --- Admins keep access to the panel ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"is_active": False}, "cannot_deactivate_self"),
        ({"role": "rahbar"}, "cannot_demote_self"),
        ({"role": "rahbar", "is_active": False}, "cannot_deactivate_self"),
    ],
)
def test_admins_cannot_lock_themselves_out(
    panel: Panel, add_user: AddUser, body: dict[str, Any], code: str
) -> None:
    add_user(Role.ADMIN, "ikkinchi")
    assert error_of(panel.change(panel.admin, **body)) == (409, code, {})
    assert panel.change(panel.admin, full_name="Yangi Ism", role="admin", is_active=True).status_code == 200


def test_one_admin_may_demote_another(panel: Panel, add_user: AddUser) -> None:
    second = add_user(Role.ADMIN, "ikkinchi")
    third = add_user(Role.ADMIN, "uchinchi")
    assert panel.change(second, role="rahbar").json()["role"] == "rahbar"
    assert panel.change(third, is_active=False).json()["is_active"] is False


def test_last_active_admin_stays(db: Session, add_user: AddUser) -> None:
    """Out of reach for a single API caller, who is an active admin; the service has to hold on its own."""
    admin = add_user(Role.ADMIN, "admin")
    add_user(Role.ADMIN, "ketgan", is_active=False)
    add_user(Role.RAHBAR, "rahbar")
    for change in (UserUpdate(is_active=False), UserUpdate(role=Role.RAHBAR)):
        with pytest.raises(ApiError, match="last_admin"):
            update_user(db, admin.id, change, actor=None, request=None)
    add_user(Role.ADMIN, "yangi")
    assert not update_user(db, admin.id, UserUpdate(is_active=False), actor=None, request=None).is_active


def test_service_without_a_caller_is_used_by_the_command_line(db: Session, trail: Trail) -> None:
    data = UserCreate(full_name="Bosh Admin", login="admin", role=Role.ADMIN, password=PASSWORD)
    user = create_user(db, data, actor=None, request=None)
    db.commit()
    [line] = trail()
    assert (line.action, line.user_id, line.ip, line.object_id) == ("user_created", None, None, str(user.id))
