"""The page "Hisobotlar": making documents, their history and downloads (TZ 4.8 page 10, 4.10)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import CurrentUser, Db, require
from app.api.errors import ApiError
from app.api.filters import report_filters
from app.core.permissions import Permission
from app.core.security import TELEGRAM_WEB, TokenKind, create_token, read_token, token_lifetime
from app.models import ReportFile
from app.models.enums import ReportKind
from app.schemas.common import Page, PageQuery, RowId
from app.schemas.reports import (
    DailyReportIn,
    LeadsReportIn,
    MatchingReportIn,
    PeriodReportIn,
    ReportIn,
    ReportLink,
    ReportOut,
    TabelReportIn,
)
from app.services.exports import documents, storage
from app.services.users import user_from_token

# A document covers the whole centre, so the permission to export alone is not enough.
_exporter = require(Permission.EXPORT, Permission.ALL_VIEW)
Exporter = Annotated[CurrentUser, Depends(_exporter)]
Admin = Annotated[CurrentUser, Depends(require(Permission.SETTINGS_MANAGE))]

MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

router = APIRouter(prefix="/reports", tags=["reports"])


def _may_wait(db: Db, _user: Exporter) -> None:
    """Strangers are refused before the queue. In it nobody holds a connection to the database."""
    db.commit()


async def _queue(_permission: Annotated[None, Depends(_may_wait)]) -> AsyncIterator[None]:
    yield


# The largest table takes a minute; three of them at once took four minutes each and the memory of a small
# server. Whoever has lost patience and asks again waits here. Two, so that a short document can overtake.
two_at_a_time = Depends(_queue, max_concurrency=2, scope="function")


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[two_at_a_time], summary="Make a document")
def create_report(body: ReportIn, request: Request, db: Db, user: Exporter) -> ReportOut:
    """Makes the file and keeps it; download it from `/reports/{id}/file`.

    Whoever may not see phone numbers gets them masked in the file too.
    """
    document = _make(db, body, user)
    row = storage.store(
        db,
        body.kind,
        document,
        body.model_dump(mode="json", by_alias=True, exclude={"kind"}, exclude_defaults=True),
        full_phones=isinstance(body, LeadsReportIn | MatchingReportIn) and user.can(Permission.PHONES_VIEW),
        user=user.row,
        request=request,
    )
    db.commit()
    return ReportOut.model_validate(row)


def _make(
    db: Session,
    body: DailyReportIn | PeriodReportIn | LeadsReportIn | MatchingReportIn | TabelReportIn,
    user: CurrentUser,
) -> documents.Document:
    full_phones = user.can(Permission.PHONES_VIEW)
    match body:
        case DailyReportIn():
            return documents.daily_summary(db, body.day)
        case PeriodReportIn():
            return documents.period_report(db, body.kind, report_filters(user, body))
        case LeadsReportIn():
            return documents.leads_table(db, report_filters(user, body), body, full_phones=full_phones)
        case MatchingReportIn():
            return documents.matching_table(db, report_filters(user, body), body, full_phones=full_phones)
    return documents.attendance_sheet(db, body.year, body.month, body.district_id)


@router.get("", summary="Documents made so far, newest first")
def list_reports(
    db: Db, _user: Exporter, paging: Annotated[PageQuery, Query()], kind: ReportKind | None = None
) -> Page[ReportOut]:
    conditions = [ReportFile.kind == kind] if kind else []
    total = db.scalar(select(func.count()).select_from(ReportFile).where(*conditions)) or 0
    rows = db.scalars(
        select(ReportFile)
        .where(*conditions)
        .options(joinedload(ReportFile.created_by))
        .order_by(ReportFile.created_at.desc(), ReportFile.id.desc())
        .offset(paging.offset)
        .limit(paging.page_size)
    )
    items = [ReportOut.model_validate(row) for row in rows]
    return Page(items=items, total=total, page=paging.page, page_size=paging.page_size)


@router.get("/{report_id}/file", response_class=FileResponse, summary="Download a document")
def download_report(report_id: RowId, request: Request, db: Db, user: Exporter) -> FileResponse:
    response = _open(db, report_id, user, request)
    db.commit()
    return response


@router.post("/{report_id}/link", summary="A link to a document that needs no sign-in, for a few minutes")
def create_link(report_id: RowId, request: Request, db: Db, user: Exporter) -> ReportLink:
    """For the Mini App: Telegram does not save files that a page hands over, it only downloads from an
    address. The app does that by itself and knows nothing of the session, hence the signature.
    """
    _open(db, report_id, user, request)  # refuses like a download; it is not one yet, so nothing is recorded
    token = create_token(TokenKind.REPORT_LINK, user.row.id, user.row.token_version, report_id=report_id)
    return ReportLink(
        path=request.app.url_path_for("download_by_link", token=token),
        expires_in=int(token_lifetime(TokenKind.REPORT_LINK).total_seconds()),
    )


@router.get("/link/{token}", response_class=FileResponse, summary="Download a document by such a link")
@router.head("/link/{token}", include_in_schema=False)
def download_by_link(token: str, request: Request, db: Db) -> FileResponse:
    """The signature stands for the user who asked for the link, with the rights of that user as they are now.

    The link works until it expires, not just once: a program may ask for the size first (HEAD), and for the
    rest of the file after a break. Every download is recorded.
    """
    claims = read_token(token, TokenKind.REPORT_LINK)
    owner = user_from_token(db, token, TokenKind.REPORT_LINK)
    if claims is None or claims.report_id is None or owner is None:
        raise ApiError(410, "link_expired")
    response = _open(db, claims.report_id, _exporter(CurrentUser(owner)), request)
    if request.method != "HEAD":
        db.commit()
    # Telegram Web fetches the file with a script of its own page.
    response.headers["Access-Control-Allow-Origin"] = TELEGRAM_WEB
    return response


def _open(db: Session, report_id: int, user: CurrentUser, request: Request) -> FileResponse:
    """The file as an answer. Its line in the trail is only kept when the caller commits."""
    full_phones = user.can(Permission.PHONES_VIEW)
    row, path = storage.open_file(db, report_id, full_phones=full_phones, user=user.row, request=request)
    extension = row.file_name[row.file_name.rfind(".") :]
    headers = {"Content-Disposition": _attachment(row.file_name)}
    return FileResponse(path, media_type=MEDIA_TYPES[extension], headers=headers)


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a document")
def delete_report(report_id: RowId, request: Request, db: Db, admin: Admin) -> None:
    """Files hold names and phone numbers of real people, they must not stay for ever."""
    path = storage.delete(db, report_id, user=admin.row, request=request)
    db.commit()
    if path:
        path.unlink(missing_ok=True)


def _attachment(file_name: str) -> str:
    """The name twice: in plain ASCII for old programs, and as it is (RFC 6266)."""
    plain = " ".join(file_name.encode("ascii", "ignore").decode().replace('"', "").split())
    return f"attachment; filename=\"{plain}\"; filename*=UTF-8''{quote(file_name, safe='')}"
