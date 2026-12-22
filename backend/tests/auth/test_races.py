"""Two requests that change accounts at the same moment.

The first part stages the overlap in one thread, on any database. The second part needs row locks and with
them PostgreSQL: one transaction stays open until the other one, in a second thread, is seen waiting for it.
"""

from __future__ import annotations

import os
import random
from collections import Counter
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any

import pytest
from argon2 import PasswordHasher
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session, sessionmaker

from app.api.errors import ApiError
from app.core.security import hash_password, verify_password
from app.models import User
from app.models.enums import Role
from app.schemas.users import UserCreate, UserUpdate
from app.services import audit
from app.services.users import change_password, create_user, end_sessions, sign_in, update_user
from tests.auth.conftest import AddUser
from tests.auth.helpers import PASSWORD, bearer, error_of

Sessions = sessionmaker[Session]
Meanwhile = Callable[[Callable[[], Any]], None]
Waits = Callable[[Future[Any]], None]

BEKZOD = UserCreate(full_name="Bekzod Sinov", login="bekzod", role=Role.RAHBAR, password=PASSWORD)
RESET_TO = "admin-bergan-parol"
RESET = UserUpdate(password=RESET_TO)


@pytest.fixture
def stolen(add_user: AddUser) -> User:
    """An account with an intruder in it. Not the oldest account: that one is locked by every change."""
    add_user(Role.ADMIN, "admin")
    return add_user(Role.RAHBAR, "aziza")


@pytest.fixture
def request_() -> Request:
    return Request({"type": "http", "headers": [], "client": ("203.0.113.7", 50000)})


def opens(sessions: Sessions, user: User, password: str) -> bool:
    with sessions() as db:
        return verify_password(password, db.scalar(select(User.password_hash).where(User.id == user.id)))


# --- Staged -------------------------------------------------------------------------------------------


@pytest.fixture
def meanwhile(monkeypatch: pytest.MonkeyPatch) -> Meanwhile:
    """`meanwhile(action)`: another request does this while ours, all its checks passed, hashes a password."""

    def plan(action: Callable[[], Any]) -> None:
        def slow_hash(password: str) -> str:
            monkeypatch.setattr("app.services.users.hash_password", hash_password)
            action()
            return hash_password(password)

        monkeypatch.setattr("app.services.users.hash_password", slow_hash)

    return plan


def test_double_tap_on_save(client: TestClient, db: Session, add_user: AddUser, meanwhile: Meanwhile) -> None:
    headers = bearer(add_user(login="admin"))
    meanwhile(lambda: add_user(Role.RAHBAR, "bekzod"))
    response = client.post("/api/users", json=BEKZOD.model_dump(), headers=headers)
    assert error_of(response) == (409, "login_taken", {})
    assert db.scalar(select(func.count()).where(User.login == "bekzod")) == 1


def test_telegram_id_is_taken_meanwhile(
    client: TestClient, db: Session, add_user: AddUser, meanwhile: Meanwhile
) -> None:
    headers, user = bearer(add_user(login="admin")), add_user(Role.RAHBAR, "bekzod")
    meanwhile(lambda: add_user(Role.RAHBAR, "zafar", telegram_id=77))
    change = {"telegram_id": 77, "full_name": "Yangi Ism", "password": "yangi-parol-27"}
    response = client.patch(f"/api/users/{user.id}", json=change, headers=headers)
    assert error_of(response) == (409, "telegram_id_taken", {})
    db.refresh(user)
    assert (user.full_name, user.telegram_id, user.token_version) == ("Sinov Bekzod", None, 0)


def test_reset_beats_a_change_that_began_earlier(
    session_factory: Sessions, stolen: User, request_: Request
) -> None:
    with session_factory() as intruder, session_factory() as admin:
        signed_in = intruder.get_one(User, stolen.id)  # the token was valid when the request arrived
        update_user(admin, stolen.id, RESET, actor=None, request=None)
        admin.commit()
        with pytest.raises(ApiError, match="wrong_password"):
            change_password(intruder, signed_in, PASSWORD, "ogri-parol-1", request_)
    assert opens(session_factory, stolen, RESET_TO)


def test_every_end_of_sessions_counts(session_factory: Sessions, stolen: User, request_: Request) -> None:
    """With the same number twice, a session that began between the two would survive the second."""
    with session_factory() as slow, session_factory() as quick:
        signed_in = slow.get_one(User, stolen.id)
        end_sessions(quick, quick.get_one(User, stolen.id), request_)
        quick.commit()
        end_sessions(slow, signed_in, request_)
        slow.commit()
        assert signed_in.token_version == 2


# --- Real, on PostgreSQL ------------------------------------------------------------------------------


def postgres(test: Any) -> Any:
    """Mark for the tests below."""
    skip = pytest.mark.skipif("TEST_POSTGRES_URL" not in os.environ, reason="TEST_POSTGRES_URL is not set")
    return pytest.mark.postgres(skip(test))


@pytest.fixture
def pool() -> Iterator[ThreadPoolExecutor]:
    with ThreadPoolExecutor() as pool:
        yield pool


@pytest.fixture
def held_up(session_factory: Sessions) -> Waits:
    """`held_up(work)` returns when the work waits for a lock of ours, and fails when it does not."""
    waiting = text(
        "SELECT count(*) FROM pg_stat_activity"
        " WHERE datname = current_database() AND wait_event_type = 'Lock'"
    )

    def watch(work: Future[Any]) -> None:
        with session_factory.kw["bind"].connect() as connection:
            connection = connection.execution_options(isolation_level="AUTOCOMMIT")
            while not connection.scalar(waiting):
                assert not work.done(), "the second request did not wait for the first one"

    return watch


@postgres
def test_two_equal_requests(session_factory: Sessions, pool: ThreadPoolExecutor, held_up: Waits) -> None:
    with session_factory() as first, session_factory() as second:
        create_user(first, BEKZOD, actor=None, request=None)
        later = pool.submit(create_user, second, BEKZOD, actor=None, request=None)
        held_up(later)
        first.commit()
        with pytest.raises(ApiError, match="login_taken"):
            later.result(timeout=10)


@postgres
def test_one_telegram_id_for_two_people(
    session_factory: Sessions, add_user: AddUser, pool: ThreadPoolExecutor, held_up: Waits
) -> None:
    user, link = add_user(Role.RAHBAR, "zafar"), {"telegram_id": 77}
    with session_factory() as first, session_factory() as second:
        create_user(first, BEKZOD.model_copy(update=link), actor=None, request=None)
        later = pool.submit(update_user, second, user.id, UserUpdate(**link), actor=None, request=None)
        held_up(later)
        first.commit()
        with pytest.raises(ApiError, match="telegram_id_taken"):
            later.result(timeout=10)


@postgres
def test_reset_during_a_password_change(
    session_factory: Sessions, stolen: User, request_: Request, pool: ThreadPoolExecutor, held_up: Waits
) -> None:
    with session_factory() as intruder, session_factory() as admin:
        change_password(intruder, intruder.get_one(User, stolen.id), PASSWORD, "ogri-parol-1", request_)
        later = pool.submit(update_user, admin, stolen.id, RESET, actor=None, request=None)
        held_up(later)
        intruder.commit()
        assert later.result(timeout=10).token_version == 2  # the intruder's new cookie says 1
        admin.commit()
    assert opens(session_factory, stolen, RESET_TO)


@postgres
def test_password_change_during_a_reset(
    session_factory: Sessions, stolen: User, request_: Request, pool: ThreadPoolExecutor, held_up: Waits
) -> None:
    with session_factory() as intruder, session_factory() as admin:
        signed_in = intruder.get_one(User, stolen.id)
        update_user(admin, stolen.id, RESET, actor=None, request=None)
        later = pool.submit(change_password, intruder, signed_in, PASSWORD, "ogri-parol-1", request_)
        held_up(later)
        admin.commit()
        with pytest.raises(ApiError, match="wrong_password"):
            later.result(timeout=10)
    assert opens(session_factory, stolen, RESET_TO)


@postgres
def test_renewed_hash_does_not_bring_the_old_password_back(
    session_factory: Sessions,
    db: Session,
    stolen: User,
    request_: Request,
    pool: ThreadPoolExecutor,
    held_up: Waits,
) -> None:
    """A sign-in replaces a hash that was made with older settings, see `password_needs_rehash`."""
    stolen.password_hash = PasswordHasher(time_cost=2, memory_cost=8, parallelism=1).hash(PASSWORD)
    db.commit()
    with session_factory() as intruder, session_factory() as admin:
        update_user(admin, stolen.id, RESET, actor=None, request=None)
        later = pool.submit(sign_in, intruder, stolen.login, PASSWORD, request_)
        held_up(later)
        admin.commit()
        with pytest.raises(ApiError, match="login_failed"):
            later.result(timeout=10)
    assert opens(session_factory, stolen, RESET_TO)


@postgres
def test_two_admins_cannot_demote_each_other_at_once(
    session_factory: Sessions, add_user: AddUser, pool: ThreadPoolExecutor, held_up: Waits
) -> None:
    one, other = add_user(Role.ADMIN, "birinchi"), add_user(Role.ADMIN, "ikkinchi")
    demote = UserUpdate(role=Role.RAHBAR)
    with session_factory() as first, session_factory() as second:
        update_user(first, other.id, demote, actor=one, request=None)
        later = pool.submit(update_user, second, one.id, demote, actor=other, request=None)
        held_up(later)
        first.commit()
        with pytest.raises(ApiError, match="last_admin"):
            later.result(timeout=10)


@postgres
def test_several_accounts_in_one_transaction(
    session_factory: Sessions, add_user: AddUser, pool: ThreadPoolExecutor, held_up: Waits
) -> None:
    """Switching an operator off closes all accounts of that person. Somebody else changes one of them."""
    users = [add_user(Role.RAHBAR, login) for login in ("aziza", "bekzod", "zafar")]
    with session_factory() as first, session_factory() as second:
        update_user(first, users[2].id, UserUpdate(is_active=False), actor=None, request=None)
        rename = UserUpdate(full_name="Yangi Ism")
        later = pool.submit(update_user, second, users[1].id, rename, actor=None, request=None)
        held_up(later)
        update_user(first, users[1].id, UserUpdate(is_active=False), actor=None, request=None)
        first.commit()
        assert later.result(timeout=10).is_active is False
        second.commit()


@postgres
def test_nobody_waits_for_a_line_of_the_trail(session_factory: Sessions, stolen: User) -> None:
    """It refers to the account of the person who acts, and that account may just be locked by a change."""
    with session_factory() as first, session_factory() as second:
        update_user(first, stolen.id, UserUpdate(full_name="Yangi Ism"), actor=None, request=None)
        second.execute(text("SET LOCAL lock_timeout = '2s'"))
        audit.record(second, "export", user=stolen)
        second.commit()


@postgres
def test_many_changes_at_once(session_factory: Sessions, add_user: AddUser, pool: ThreadPoolExecutor) -> None:
    """PostgreSQL ends requests that wait for each other with an error. Here nobody must get one."""
    admins = [add_user(Role.ADMIN, f"admin{number}") for number in range(4)]
    changes = [UserUpdate(role=Role.RAHBAR), UserUpdate(is_active=False), UserUpdate(full_name="Yangi Ism")]

    def change(number: int) -> str:
        actor, target = random.sample(admins, 2)
        with session_factory() as db:
            try:
                update_user(db, target.id, changes[number % 3], actor=actor, request=None)
            except ApiError as error:
                return error.code
            db.commit()
            return "done"

    for _ in range(10):
        with session_factory.begin() as db:
            db.execute(update(User).values(role=Role.ADMIN, is_active=True))
        results = Counter(pool.map(change, range(12)))
        assert results.keys() <= {"done", "last_admin"}
        with session_factory() as db:
            assert db.scalars(select(User.id).where(User.role == Role.ADMIN, User.is_active)).all()
