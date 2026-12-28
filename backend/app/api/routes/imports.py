"""Uploading files, the column wizard and the import history (TZ 4.8 page 11, 4.9)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated, Any, BinaryIO

from anyio import CapacityLimiter, to_thread
from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, sessionmaker
from starlette.datastructures import UploadFile
from starlette.types import Message

from app.api.deps import CurrentUser, Db, require
from app.api.errors import ApiError
from app.core.config import get_settings
from app.core.permissions import Permission
from app.db.session import get_sessionmaker
from app.models import ImportBatch
from app.models.enums import ImportKind, ImportStatus
from app.schemas.common import Page, PageQuery, RowId
from app.schemas.imports import (
    ImportBatchDetail,
    ImportBatchOut,
    ImportKindIn,
    ImportMappingIn,
    ImportPreview,
    ImportUploadOut,
    SourceFreshness,
    UploadForm,
)
from app.services.app_settings import load_settings
from app.services.importers import service
from app.services.importers.files import MB
from app.services.importers.freshness import source_freshness

FORM_OVERHEAD = 64 * 1024  # boundaries, part headers and the small fields around the file

# Imports run one after another. They wait for their turn here and not in a thread: the application has forty
# threads for everything, and forty waiting files would stop every page until the import before them is over.
_turn = CapacityLimiter(1)

ImportUser = Annotated[CurrentUser, Depends(require(Permission.IMPORT))]
Viewer = Annotated[CurrentUser, Depends(require(Permission.OVERVIEW_VIEW))]
SessionFactory = Annotated[sessionmaker[Session], Depends(get_sessionmaker)]

router = APIRouter(prefix="/imports", tags=["imports"])


@dataclass(frozen=True, slots=True)
class ReceivedFile:
    stream: BinaryIO
    name: str | None
    form: UploadForm


async def receive_file(request: Request, db: Db, _user: ImportUser) -> AsyncIterator[ReceivedFile]:
    """The multipart body, read only after the permission check and only up to the allowed size.

    A body declared as an endpoint parameter would be received and written to a temporary file first, so
    that anybody could fill the disk without an account.
    """
    db.commit()  # gives the connection back: over a slow line the file takes minutes
    limit = get_settings().max_upload_mb
    refusal = ApiError(413, "file_too_large", max_mb=limit)
    bytes_left = limit * MB + FORM_OVERHEAD
    if int(request.headers.get("content-length") or 0) > bytes_left:
        raise refusal

    async def receive() -> Message:
        """Counts what arrives, because a body sent in chunks does not declare its size."""
        nonlocal bytes_left
        message = await request.receive()
        bytes_left -= len(message.get("body", b""))
        if bytes_left < 0:
            raise refusal
        return message

    limited = Request(request.scope, receive)
    async with limited.form(max_files=1, max_fields=10, max_part_size=1024) as body:
        file = body.get("file")
        if not isinstance(file, UploadFile):
            raise ApiError(422, "file_required")
        try:
            form = UploadForm.model_validate({name: value for name, value in body.items() if value != ""})
        except ValidationError as error:
            raise RequestValidationError(error.errors()) from error
        yield ReceivedFile(file.file, file.filename, form)


def _upload_schema() -> dict[str, Any]:
    """The body for the API description, which cannot see it in the parameters of the endpoint."""
    fields = UploadForm.model_json_schema(ref_template="#/components/schemas/{model}")["properties"]
    file = {"type": "string", "format": "binary"}
    schema = {"type": "object", "required": ["file"], "properties": {"file": file, **fields}}
    return {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": schema}}}}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_200_OK: {"model": ImportUploadOut, "description": "The file was imported before"}},
    openapi_extra=_upload_schema(),
    # Twice the size of the largest file: `receive_file` has to stop first, its answer names the allowed size.
    max_body_size=2 * get_settings().max_upload_mb * MB,
)
def upload(
    file: Annotated[ReceivedFile, Depends(receive_file)],
    request: Request,
    response: Response,
    db: Db,
    user: ImportUser,
    jobs: BackgroundTasks,
    session_factory: SessionFactory,
) -> ImportUploadOut:
    """Store a file and start its import, unless the kind or the columns have to be chosen first."""
    result = service.create_batch(
        db,
        file.stream,
        file.name,
        file.form.kind,
        user=user.row,
        request=request,
        force=file.form.force,
        remap=file.form.remap,
    )
    db.commit()
    if result.is_duplicate:
        response.status_code = status.HTTP_200_OK
    else:
        _start_job(jobs, session_factory, result.batch)
    known = ImportBatchOut.model_validate(result.batch).model_dump()
    return ImportUploadOut(**known, duplicate=result.is_duplicate)


def _start_job(jobs: BackgroundTasks, session_factory: sessionmaker[Session], batch: ImportBatch) -> None:
    if batch.status == ImportStatus.RUNNING:
        jobs.add_task(_run_in_turn, session_factory, batch.id)


async def _run_in_turn(session_factory: sessionmaker[Session], batch_id: int) -> None:
    await to_thread.run_sync(service.run_batch, session_factory, batch_id, limiter=_turn)


@router.get("")
def list_imports(
    db: Db,
    _user: ImportUser,
    paging: Annotated[PageQuery, Query()],
    kind: ImportKind | None = None,
    states: Annotated[list[ImportStatus] | None, Query(alias="status")] = None,
) -> Page[ImportBatchOut]:
    """The import history, newest first. `status` may be given several times."""
    conditions = [ImportBatch.kind == kind] if kind else []
    if states:
        conditions.append(ImportBatch.status.in_(states))
    total = db.scalar(select(func.count()).select_from(ImportBatch).where(*conditions)) or 0
    rows = db.scalars(
        select(ImportBatch)
        .where(*conditions)
        .options(joinedload(ImportBatch.uploaded_by))
        .order_by(ImportBatch.created_at.desc(), ImportBatch.id.desc())
        .offset(paging.offset)
        .limit(paging.page_size)
    )
    items = [ImportBatchOut.model_validate(row) for row in rows]
    return Page(items=items, total=total, page=paging.page, page_size=paging.page_size)


@router.get("/freshness")
def show_freshness(db: Db, _user: Viewer) -> list[SourceFreshness]:
    """When each data source was last updated."""
    return source_freshness(db, load_settings(db).freshness)


@router.get("/{batch_id}", response_model=ImportBatchDetail)
def show_import(batch_id: RowId, db: Db, _user: ImportUser) -> ImportBatch:
    """One import with its row errors (the first 500)."""
    return service.get_batch(db, batch_id)


@router.get("/{batch_id}/preview")
def preview_import(
    batch_id: RowId, db: Db, _user: ImportUser, pick: Annotated[list[str] | None, Query(max_length=20)] = None
) -> ImportPreview:
    """Columns and suggestions for the wizard.

    `pick=field:header` puts the user's current choice in place of a suggestion; ask again with it when the
    column of a status field changes, because the texts to be matched change with it.
    """
    picks = dict(item.split(":", 1) for item in pick or [] if ":" in item)
    return service.preview(db, batch_id, picks)


@router.post("/{batch_id}/mapping", response_model=ImportBatchOut)
def submit_mapping(
    batch_id: RowId,
    body: ImportMappingIn,
    request: Request,
    db: Db,
    user: ImportUser,
    jobs: BackgroundTasks,
    session_factory: SessionFactory,
) -> ImportBatch:
    """The answer of the column wizard; starts the import."""
    batch = service.submit_mapping(db, batch_id, body, user=user.row, request=request)
    db.commit()
    _start_job(jobs, session_factory, batch)
    return batch


@router.post("/{batch_id}/kind", response_model=ImportBatchOut)
def choose_kind(
    batch_id: RowId,
    body: ImportKindIn,
    request: Request,
    db: Db,
    user: ImportUser,
    jobs: BackgroundTasks,
    session_factory: SessionFactory,
) -> ImportBatch:
    """Name the kind of a file that was not recognised or was recognised wrongly."""
    batch = service.choose_kind(db, batch_id, body.kind, user=user.row, request=request)
    db.commit()
    _start_job(jobs, session_factory, batch)
    return batch
