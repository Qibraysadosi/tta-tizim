"""Panel accounts and the audit trail, both for admins only."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from app.api.deps import CurrentUser, Db, require
from app.core.clock import day_bounds
from app.core.permissions import Permission
from app.models import AuditLog, User
from app.schemas.common import PLAIN_TEXT, Day, Page, PageQuery, RowId
from app.schemas.users import AuditEntry, UserCreate, UserOut, UserUpdate
from app.services import users

Admin = Annotated[CurrentUser, Depends(require(Permission.USERS_MANAGE))]

router = APIRouter(prefix="/users", tags=["users"])
audit_router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=list[UserOut])
def list_users(db: Db, _admin: Admin) -> Sequence[User]:
    """Everybody: active accounts first, then by name."""
    return db.scalars(select(User).order_by(User.is_active.desc(), User.full_name, User.id)).all()


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreate, request: Request, db: Db, admin: Admin) -> User:
    user = users.create_user(db, body, actor=admin.row, request=request)
    db.commit()
    return user


@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: RowId, body: UserUpdate, request: Request, db: Db, admin: Admin) -> User:
    user = users.update_user(db, user_id, body, actor=admin.row, request=request)
    db.commit()
    return user


@audit_router.get("")
def list_audit(
    db: Db,
    _admin: Admin,
    paging: Annotated[PageQuery, Query()],
    action: Annotated[str | None, Query(pattern=PLAIN_TEXT, max_length=60)] = None,
    user_id: RowId | None = None,
    first_day: Annotated[Day | None, Query(alias="from")] = None,
    last_day: Annotated[Day | None, Query(alias="to")] = None,
) -> Page[AuditEntry]:
    """The trail, newest first. `from` and `to` are Tashkent days, both included."""
    conditions = []
    if action:
        conditions.append(AuditLog.action == action)
    if user_id:
        conditions.append(AuditLog.user_id == user_id)
    if first_day:
        conditions.append(AuditLog.at >= day_bounds(first_day, first_day)[0])
    if last_day:
        conditions.append(AuditLog.at < day_bounds(last_day, last_day)[1])

    total = db.scalar(select(func.count()).select_from(AuditLog).where(*conditions)) or 0
    rows = db.scalars(
        select(AuditLog)
        .where(*conditions)
        .options(joinedload(AuditLog.user))
        .order_by(AuditLog.at.desc(), AuditLog.id.desc())
        .offset(paging.offset)
        .limit(paging.page_size)
    )
    return Page(
        items=[_entry(row) for row in rows], total=total, page=paging.page, page_size=paging.page_size
    )


def _entry(row: AuditLog) -> AuditEntry:
    return AuditEntry(
        id=row.id,
        at=row.at,
        user_id=row.user_id,
        user_name=row.user.full_name if row.user else None,
        action=row.action,
        object_type=row.object_type,
        object_id=row.object_id,
        ip=row.ip,
        detail=row.detail,
    )
