"""How often somebody who only sees masked numbers may look for a whole one (QARORLAR 41).

A masked number hides five digits, and a search with all of them says whether it was right. A program would
try every combination within an hour, so the number of different attempts is limited, like that of sign-ins.
"""

from __future__ import annotations

import re
from datetime import timedelta

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utc_now
from app.core.security import keyed_digest
from app.models import AuditLog, User
from app.services import audit
from app.services.normalize import normalize_phone

ACTION = "phone_search"
MIN_DIGITS = 7  # a number without the code of the operator; fewer digits find nobody
ALLOWED = 30
WINDOW = timedelta(minutes=10)


def check(db: Session, user: User, text: str, request: Request) -> None:
    """Refuse the search when it is one too many; otherwise it leaves a line in the audit trail (committed).

    The trail keeps a digest instead of the number. By the digest the same number is known again: the next
    page of the list or a refresh of the page is not another attempt.
    """
    digits = re.sub(r"[^0-9]", "", text)  # as the search reads them: foreign digits would hide a new number
    if len(digits) < MIN_DIGITS:
        return
    digest = keyed_digest(normalize_phone(digits) or digits)
    attempts = (
        select(AuditLog.at)
        .where(AuditLog.action == ACTION, AuditLog.user_id == user.id, AuditLog.at > utc_now() - WINDOW)
        .order_by(AuditLog.id.desc())
    )
    if db.scalar(attempts.where(AuditLog.object_id == digest).limit(1)):
        return
    audit.refuse_too_many(db, [(attempts, ALLOWED)], WINDOW, "too_many_searches")
    audit.record(db, ACTION, user=user, request=request, object_type="phone", object_id=digest)
    db.commit()
