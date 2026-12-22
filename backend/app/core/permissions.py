"""Who may do what (TZ 4.11). The only place where a role is translated into permissions."""

from __future__ import annotations

from enum import StrEnum

from app.models.enums import Role


class Permission(StrEnum):
    OVERVIEW_VIEW = "overview:view"
    OWN_VIEW = "own:view"  # statistics and leads of the operator the user is linked to
    ALL_VIEW = "all:view"  # every page and every operator
    PHONES_VIEW = "phones:view"  # phone numbers without masking
    EXPORT = "export"
    IMPORT = "import"
    SETTINGS_MANAGE = "settings:manage"
    USERS_MANAGE = "users:manage"
    TOKENS_MANAGE = "tokens:manage"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.ADMIN: frozenset(Permission),
    Role.RAHBAR: frozenset(
        {
            Permission.OVERVIEW_VIEW,
            Permission.OWN_VIEW,
            Permission.ALL_VIEW,
            Permission.PHONES_VIEW,
            Permission.EXPORT,
        }
    ),
    Role.OPERATOR: frozenset({Permission.OVERVIEW_VIEW, Permission.OWN_VIEW}),
}
