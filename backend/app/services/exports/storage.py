"""Finished documents: files in DATA_DIR/reports, each with its row in `report_files` (TZ 4.8 page 10, 4.12).

Files are stored under random names and only opened through their rows. Functions change the current
transaction and leave the commit to the caller.
"""

from __future__ import annotations

import os
import re
import secrets
import stat
import tempfile
from contextlib import suppress
from datetime import timedelta
from pathlib import Path
from typing import Any

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.core.clock import utc_now
from app.core.config import get_settings
from app.models import ReportFile, User
from app.models.enums import ReportKind
from app.services import audit
from app.services.exports.documents import Document

LEFTOVER_AGE = timedelta(days=1)
_STORED_NAME = re.compile(r"[0-9a-f]{32}")
_SHEET_NAME = re.compile(r"openpyxl\.[a-z0-9_]{8}")  # what openpyxl calls a sheet that it is writing


def store(
    db: Session,
    kind: ReportKind,
    document: Document,
    order: dict[str, Any],
    *,
    full_phones: bool,
    user: User,
    request: Request | None = None,
) -> ReportFile:
    """Write the document to disk. `order` is what the user asked for, for the history and the audit."""
    remove_leftovers(db)
    stored_name = secrets.token_hex(16)
    path = get_settings().reports_dir / stored_name
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
            document.write(stream)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    row = ReportFile(
        kind=kind,
        period_start=document.first_day,
        period_end=document.last_day,
        params={"order": order, "full_phones": full_phones},
        file_name=document.file_name,
        stored_name=stored_name,
        file_size=path.stat().st_size,
        created_by=user,
    )
    db.add(row)
    db.flush()
    _record(db, "report_created", row, user, request, order=order)
    return row


def open_file(
    db: Session, report_id: int, *, full_phones: bool, user: User, request: Request | None = None
) -> tuple[ReportFile, Path]:
    """The stored file, for a download. Whoever may not see phone numbers gets none from old files either."""
    row = _get(db, report_id)
    if row.params.get("full_phones") and not full_phones:
        raise ApiError(403, "forbidden")
    path = _path(row)
    if path is None or not path.is_file():
        raise ApiError(404, "report_file_missing")
    _record(db, "report_downloaded", row, user, request)
    return row, path


def delete(db: Session, report_id: int, *, user: User, request: Request | None = None) -> Path | None:
    """Forget a document. Returns its file, which the caller removes after the commit."""
    row = _get(db, report_id)
    _record(db, "report_deleted", row, user, request)
    db.delete(row)
    return _path(row)


def remove_leftovers(db: Session) -> None:
    """Files without a row: the server stopped or the database failed between the one and the other.

    A workbook that could not be finished, for instance on a full disk, leaves its sheets in the folder for
    temporary files, with names and phone numbers in them. Other programs use that folder, too: whatever does
    not have such a name or belongs to another user stays.
    """
    known = set(db.scalars(select(ReportFile.stored_name)))
    for path in get_settings().reports_dir.glob("*"):
        if _STORED_NAME.fullmatch(path.name) and path.name not in known:
            _remove_old(path)
    for path in Path(tempfile.gettempdir()).glob("openpyxl.*"):
        if _SHEET_NAME.fullmatch(path.name):
            _remove_old(path, owner=os.geteuid())


def _remove_old(path: Path, owner: int | None = None) -> None:
    with suppress(FileNotFoundError):  # another request may be removing it at the same moment
        found = path.lstat()
        is_ours = stat.S_ISREG(found.st_mode) and owner in (None, found.st_uid)
        if is_ours and found.st_mtime < (utc_now() - LEFTOVER_AGE).timestamp():
            path.unlink()


def _get(db: Session, report_id: int) -> ReportFile:
    row = db.get(ReportFile, report_id)
    if row is None:
        raise ApiError(404, "report_not_found")
    return row


def _path(row: ReportFile) -> Path | None:
    """The file of a row. A name that `store` has not given is ignored: a row that somebody has changed must
    not open or delete any other file of the server.
    """
    return get_settings().reports_dir / row.stored_name if _STORED_NAME.fullmatch(row.stored_name) else None


def _record(
    db: Session, action: str, row: ReportFile, user: User, request: Request | None, **detail: Any
) -> None:
    detail |= {"kind": row.kind, "file_name": row.file_name}
    audit.record(db, action, user=user, request=request, object_type="report", object_id=row.id, **detail)
