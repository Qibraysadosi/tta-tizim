"""The page "Hisobotlar": making documents, their history and downloads (TZ 4.8 page 10, 4.10)."""

from __future__ import annotations

from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import CurrentUser, Db, require
from app.api.filters import report_filters
from app.core.permissions import Permission
from app.models import ReportFile
from app.models.enums import ReportKind
from app.schemas.common import Page, PageQuery, RowId
from app.schemas.reports import (
    DailyReportIn,
    MatchingReportIn,
    PeriodReportIn,
    ReportIn,
    ReportOut,
    TabelReportIn,
)
from app.services.exports import documents, storage

# A document covers the whole centre, so the permission to export alone is not enough.
Exporter = Annotated[CurrentUser, Depends(require(Permission.EXPORT, Permission.ALL_VIEW))]
Admin = Annotated[CurrentUser, Depends(require(Permission.SETTINGS_MANAGE))]

MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("", status_code=status.HTTP_201_CREATED, summary="Make a document")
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
        full_phones=isinstance(body, MatchingReportIn) and user.can(Permission.PHONES_VIEW),
        user=user.row,
        request=request,
    )
    db.commit()
    return ReportOut.model_validate(row)


def _make(
    db: Session, body: DailyReportIn | PeriodReportIn | MatchingReportIn | TabelReportIn, user: CurrentUser
) -> documents.Document:
    match body:
        case DailyReportIn():
            return documents.daily_summary(db, body.day)
        case PeriodReportIn():
            return documents.period_report(db, body.kind, report_filters(user, body))
        case MatchingReportIn():
            full_phones = user.can(Permission.PHONES_VIEW)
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
    full_phones = user.can(Permission.PHONES_VIEW)
    row, path = storage.open_file(db, report_id, full_phones=full_phones, user=user.row, request=request)
    db.commit()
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
