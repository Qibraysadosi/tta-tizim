"""Fills an empty panel with the synthetic training centre of `sintetik/` (TZ 4.13): `python -m app.cli demo`.

The generator writes the same kinds of files that the owner exports, and they go through the real importers,
so the demo shows exactly what such files would give. A database that already holds leads or imports is
refused: invented people must never mix with real ones.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

from sintetik.catalog import OPERATORS
from sintetik.files import OPERATOR_IDS, write_all
from sintetik.world import WorldConfig, build_world
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import to_local, utc_now
from app.db.seed import ensure_defaults
from app.models import ImportBatch, Lead, Operator, User
from app.models.enums import ImportStatus, Role
from app.schemas.users import UserCreate
from app.services.importers import service
from app.services.users import create_user

ACCOUNTS = {
    Role.ADMIN: "Demo administrator",
    Role.RAHBAR: "Demo rahbar",
    Role.OPERATOR: "Demo operator",
}


class DemoRefused(Exception):
    """The database is in use."""


class DemoFailed(Exception):
    """An importer did not accept a generated file; `args` are the file name and the code of the failure."""


def fill(
    session_factory: sessionmaker[Session], folder: Path, config: WorldConfig, password: str
) -> Iterator[ImportBatch]:
    """Write the sample files into `folder`, import them one by one and add an account for every role.

    Yields the finished imports, because the whole takes a minute or two and somebody is watching.

    The files have the usual mistakes, so that the lists of problems are not empty either. On the present day
    nothing happens later than now: a list of calls that nobody has made yet looks like an error of the panel.
    """
    now = to_local(utc_now())
    is_over = config.end < now.date()
    config = replace(config, has_mistakes=True, now=config.now if is_over else min(config.now, now.time()))
    with session_factory() as db:
        if db.scalar(select(Lead.id).limit(1)) or db.scalar(select(ImportBatch.id).limit(1)):
            raise DemoRefused
        ensure_defaults(db)
        _add_operators(db)
        _add_accounts(db, password)
        db.commit()
    for path in write_all(build_world(config), folder):
        yield _import(session_factory, path)


def _add_operators(db: Session) -> None:
    """The owner enters the operators on the Settings page; without them all calls would be "unknown"."""
    known = set(db.scalars(select(Operator.telegram_id)))
    for telegram_id, (name, username, *_habits) in zip(OPERATOR_IDS, OPERATORS, strict=True):
        if telegram_id not in known:
            db.add(Operator(display_name=name, telegram_username=username, telegram_id=telegram_id))
    db.flush()


def _add_accounts(db: Session, password: str) -> None:
    """One account per role; its login is the name of the role. An account that exists is left alone."""
    taken = set(db.scalars(select(User.login)))
    first_operator = db.scalar(select(Operator.id).where(Operator.telegram_id == OPERATOR_IDS[0]))
    for role, full_name in ACCOUNTS.items():
        if role.value not in taken:
            account = UserCreate(
                full_name=full_name,
                login=role.value,
                role=role,
                password=password,
                operator_id=first_operator if role is Role.OPERATOR else None,
            )
            create_user(db, account, actor=None, request=None)


def _import(session_factory: sessionmaker[Session], path: Path) -> ImportBatch:
    """Upload the file and agree with everything the column wizard suggests."""
    with session_factory() as db, path.open("rb") as stream:
        batch = service.create_batch(db, stream, path.name).batch
        if batch.status is ImportStatus.NEEDS_MAPPING:
            service.submit_mapping(db, batch.id, service.preview(db, batch.id).suggested_answer())
        db.commit()
        service.run_batch(session_factory, batch.id)
        db.refresh(batch)
        if batch.status is not ImportStatus.DONE:
            raise DemoFailed(path.name, batch.summary.get("code", batch.status.value))
        return batch
