"""The audit trail: who did what in the panel, when and from which address (TZ 4.10, 4.12).

It is also what limits are counted by: failed sign-ins (services/users.py), searches for whole phone numbers
(services/phone_search.py).
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any

from fastapi import Request
from pydantic_core import to_jsonable_python
from sqlalchemy import Select
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.core.clock import utc_now
from app.core.security import client_ip
from app.models import AuditLog, User

LOGIN = "login"
LOGIN_FAILED = "login_failed"

# International numbers with a plus sign, or local ones in any usual spelling: 001234567, 998 00 123-45-67,
# 00.123.45.67. Phones and word processors like to replace the hyphens with typographic dashes.
_GAP = r"[\s()./‐‑‒–—−-]*"
_PHONE = re.compile(
    rf"\+\d(?:{_GAP}\d){{8,14}}"
    rf"|(?<!\d)(?:998{_GAP})?\d{{2}}{_GAP}\d{{3}}{_GAP}\d{{2}}{_GAP}\d{{2}}(?!\d)"
)


def record(
    db: Session,
    action: str,
    *,
    user: User | None = None,
    request: Request | None = None,
    object_type: str | None = None,
    object_id: str | int | None = None,
    **detail: Any,
) -> AuditLog:
    """Add a line to the trail as part of the current transaction (the caller commits).

    Never pass a password or a token. Phone numbers may hide in free text such as a search query, so
    everything in `detail` that looks like one is masked here. Database rows are refused with an error:
    they would bring all their columns along, a user's password hash included.
    """
    entry = AuditLog(
        at=utc_now(),
        user_id=user.id if user else None,
        action=action,
        object_type=object_type,
        object_id=None if object_id is None else str(object_id),
        ip=client_ip(request) if request else None,
        detail=_without_phones(to_jsonable_python(detail)),
    )
    db.add(entry)
    return entry


def refuse_too_many(
    db: Session, counted: Iterable[tuple[Select[tuple[datetime]], int]], window: timedelta, code: str
) -> None:
    """Refuse a request while one of its limits is used up, and say when it may come again.

    Each limit is a query for the moments of the lines that count, newest first and inside the window,
    together with the number that is allowed. A limit of N is used up when there is an N-th newest line; that
    one has to leave the window first.
    """
    decisive = [db.scalar(query.offset(allowed - 1).limit(1)) for query, allowed in counted]
    blocking = [moment for moment in decisive if moment]
    if blocking:
        seconds = math.ceil((max(blocking) + window - utc_now()).total_seconds())
        raise ApiError(429, code, headers={"Retry-After": str(seconds)}, retry_after_seconds=seconds)


def _without_phones(value: Any) -> Any:
    if isinstance(value, str):
        return _PHONE.sub("***", value)
    if isinstance(value, dict):
        return {key: _without_phones(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_without_phones(item) for item in value]
    return value
