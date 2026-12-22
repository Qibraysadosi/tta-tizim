"""Dependencies of the endpoints: a database session and the signed-in user.

    @router.get("/leads")
    def list_leads(db: Db, user: Annotated[CurrentUser, Depends(require(Permission.OWN_VIEW))]) -> ...:
        operator_id = user.operator_scope  # None: no restriction

Access is always decided here, on the server; hiding a button in the interface is not enough (TZ 4.11).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.core.permissions import ROLE_PERMISSIONS, Permission
from app.core.security import TokenKind
from app.db.session import get_db
from app.models import User
from app.models.enums import Role
from app.services.users import user_from_token

Db = Annotated[Session, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False, description="Access token from /api/auth/login")


class CurrentUser:
    """The signed-in user: the database row together with what the role allows."""

    def __init__(self, row: User) -> None:
        self.row = row
        self.role = Role(row.role)
        self.permissions = ROLE_PERMISSIONS[self.role]

    def can(self, permission: Permission) -> bool:
        return permission in self.permissions

    @property
    def operator_scope(self) -> int | None:
        """The operator whose data the user is limited to; None when there is no limit.

        An operator account that lost its link must not pass for an unlimited one, hence the error.
        """
        if self.can(Permission.ALL_VIEW):
            return None
        if self.row.operator_id is None:
            raise ApiError(403, "operator_not_linked")
        return self.row.operator_id


def get_current_user(
    db: Db, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> CurrentUser:
    """Anyone who is signed in. Role and status are read from the database, never from the token."""
    token = credentials.credentials if credentials else None
    user = user_from_token(db, token, TokenKind.ACCESS)
    if user is None:
        raise ApiError(401, "not_authenticated")
    return CurrentUser(user)


def require(*permissions: Permission) -> Callable[[CurrentUser], CurrentUser]:
    """Dependency that lets in only users who have all these permissions."""

    def check(user: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
        if not all(user.can(permission) for permission in permissions):
            raise ApiError(403, "forbidden")
        _ = user.operator_scope  # refuses an operator account that is not linked to an operator
        return user

    return check
