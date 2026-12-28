"""Life cycle of an import: upload, column wizard, background job (TZ 4.9).

    uploaded ──► needs_mapping ◄─► running ──► done
        └─────────────────────────────┘ └────► failed

A batch stays `uploaded` only while its kind is unknown and the user has to choose it. `running` means
"accepted": the job starts at once or right after the import before it. The job goes back to `needs_mapping`
when the file raises a question (`ImportQuestion`). The uploaded file holds personal data, so it is deleted
as soon as the batch is finished, however it ended (setting KEEP_UPLOADS).

Functions change the current transaction and leave the commit to the caller; `run_batch` is a job of its own.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import secrets
import threading
import traceback
import unicodedata
from collections.abc import Iterator, Mapping
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import BinaryIO

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.errors import ApiError
from app.core.clock import utc_now
from app.core.config import get_settings
from app.models import ImportBatch, ImportMapping, User
from app.models.enums import ImportKind, ImportStatus
from app.schemas.imports import ImportMappingIn, ImportPreview
from app.services import audit, pipeline
from app.services.app_settings import load_settings
from app.services.dictionaries import load_dictionaries
from app.services.importers import mapping
from app.services.importers.base import (
    CONFIRMED,
    ColumnMapping,
    ImportContext,
    ImportFailed,
    ImportQuestion,
    ImportReport,
)
from app.services.importers.detect import detect
from app.services.importers.files import MB
from app.services.importers.freshness import DATA_UNTIL, last_day_inside
from app.services.importers.mapping import FileTables, TabularImporter
from app.services.importers.registry import get_importer
from app.services.importers.snapshot import FULL_SNAPSHOT
from app.services.importers.wizard import describe_file

logger = logging.getLogger(__name__)

WAITING = (ImportStatus.UPLOADED, ImportStatus.NEEDS_MAPPING)
LEFTOVER_AGE = timedelta(days=7)
# Option of a file that still waits: the user wants to choose the columns again although they are known. The
# question about the kind of the file comes first, and that answer must not make the panel forget the wish.
REMAP = "remap"
MAX_FILE_NAME = 150

# Imports run one after another, so that two recalculations never interleave: the lock serves this process,
# the advisory lock of PostgreSQL all others.
_one_at_a_time = threading.Lock()
DATABASE_LOCK = 4_090_001

_STORED_NAME = re.compile(r"[0-9a-f]{32}")


# --- Upload -----------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Upload:
    batch: ImportBatch
    is_duplicate: bool  # this very file has been imported before; `batch` is that import


def create_batch(
    db: Session,
    stream: BinaryIO,
    file_name: str | None,
    kind: ImportKind | None = None,
    *,
    user: User | None = None,
    request: Request | None = None,
    force: bool = False,
    remap: bool = False,
) -> Upload:
    """Store an uploaded file and take it as far as possible without the user.

    `force` imports a file again that is already in the database; `remap` does that too and opens the column
    wizard even when the columns are known, which is the way to correct a wrong answer.
    """
    remove_leftovers(db)
    stored = _store(stream)
    if not (force or remap) and (earlier := _imported_before(db, stored.sha256, kind)):
        _path(stored.name).unlink()
        return Upload(earlier, is_duplicate=True)
    batch = ImportBatch(
        kind=kind,
        status=ImportStatus.UPLOADED,
        file_name=display_name(file_name),
        file_size=stored.size,
        sha256=stored.sha256,
        stored_name=stored.name,
        uploaded_by_id=user.id if user else None,
        options={REMAP: True} if remap else {},
    )
    db.add(batch)
    db.flush()
    _record(db, "import_uploaded", batch, user, request, file_name=batch.file_name)
    _advance(db, batch)
    return Upload(batch, is_duplicate=False)


@dataclass(frozen=True, slots=True)
class _StoredFile:
    name: str
    size: int
    sha256: str


def _path(stored_name: str) -> Path:
    return get_settings().uploads_dir / stored_name


def _file_of(batch: ImportBatch) -> Path:
    if not batch.stored_name or not _path(batch.stored_name).is_file():
        raise ImportFailed("file_missing")
    return _path(batch.stored_name)


def _store(stream: BinaryIO) -> _StoredFile:
    """Copy the upload to disk under a random name that says nothing about the user's file."""
    limit = get_settings().max_upload_mb
    get_settings().uploads_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    name = secrets.token_hex(16)
    digest = hashlib.sha256()
    size = 0
    try:
        with open(_path(name), "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as target:
            while chunk := stream.read(MB):
                size += len(chunk)
                if size > limit * MB:
                    raise ApiError(413, "file_too_large", max_mb=limit)
                digest.update(chunk)
                target.write(chunk)
        if not size:
            raise ApiError(422, "file_empty")
    except BaseException:
        _path(name).unlink(missing_ok=True)
        raise
    return _StoredFile(name, size, digest.hexdigest())


def display_name(raw: str | None) -> str:
    """The user's file name, only ever shown on the screen: no folders, control or direction characters."""
    last_part = re.split(r"[\\/]", raw or "")[-1]
    visible = "".join(char for char in last_part if unicodedata.category(char)[0] != "C")
    name = " ".join(visible.split())
    stem, _dot, extension = name.rpartition(".")
    if stem and 0 < len(extension) <= 10:
        return f"{stem[:MAX_FILE_NAME]}.{extension}"
    return name.strip(".")[:MAX_FILE_NAME] or "fayl"


def _imported_before(db: Session, sha256: str, kind: ImportKind | None) -> ImportBatch | None:
    query = select(ImportBatch).where(ImportBatch.sha256 == sha256, ImportBatch.status == ImportStatus.DONE)
    if kind:
        query = query.where(ImportBatch.kind == kind)
    return db.scalar(query.order_by(ImportBatch.id.desc()).limit(1))


# --- Kind and columns -------------------------------------------------------------------------------------


def _advance(db: Session, batch: ImportBatch) -> None:
    """Leave `uploaded`: recognise the file, then start the job or ask for the columns."""
    try:
        path = _file_of(batch)
        batch.kind = batch.kind or detect(path)
        if batch.kind is None:
            return
        importer = get_importer(batch.kind)
        if isinstance(importer, TabularImporter):
            with mapping.open_tables(path, importer.fields) as source:
                saved = None if batch.options.get(REMAP) else _known_mapping(db, importer, source)
            if saved is None:
                batch.status = ImportStatus.NEEDS_MAPPING
                return
            saved.last_used_at = utc_now()
            batch.mapping = saved
            batch.options = {**importer.options, **saved.options}
        batch.status = ImportStatus.RUNNING
    except ImportFailed as error:
        _fail(db, batch, error)


def _known_mapping(db: Session, importer: TabularImporter, source: FileTables) -> ImportMapping | None:
    """The answer given for the same columns earlier, unless the file holds something it does not cover."""
    headers = source.headers()
    saved = mapping.find_mapping(db, importer.kind, headers.values())
    if saved is None or not set(saved.columns.values()) <= headers.keys() or _has_failed(db, saved):
        return None
    tables = source.mapped(saved.columns)
    for spec in importer.fields:
        if spec.kind == "status":
            texts = mapping.count_values(tables, spec.name)
            if texts.keys() - saved.value_map.get(spec.name, {}).keys():
                return None
    return saved


def _has_failed(db: Session, saved: ImportMapping) -> bool:
    """Could not a single row be read with this answer the last time? Then the wizard offers it once more, but
    nothing is imported with it: the same file would fail again and again without a question."""
    ended = ImportBatch.status.in_((ImportStatus.DONE, ImportStatus.FAILED))
    query = select(ImportBatch.summary).where(ImportBatch.mapping_id == saved.id, ended)
    summary = db.scalar(query.order_by(ImportBatch.id.desc()).limit(1))
    return summary is not None and summary.get("code") == "all_rows_failed"


def get_batch(db: Session, batch_id: int, *, lock: bool = False) -> ImportBatch:
    """`lock` holds the batch until the end of the transaction: two quick clicks must not start two jobs."""
    batch = db.get(ImportBatch, batch_id, with_for_update=lock)
    if batch is None:
        raise ApiError(404, "import_not_found")
    return batch


def _require_status(batch: ImportBatch, *statuses: ImportStatus) -> None:
    if batch.status not in statuses:
        raise ApiError(409, "import_not_waiting")


def choose_kind(
    db: Session, batch_id: int, kind: ImportKind, *, user: User | None = None, request: Request | None = None
) -> ImportBatch:
    """The user names the kind of a file that was not recognised, or corrects a wrong guess."""
    batch = get_batch(db, batch_id, lock=True)
    _require_status(batch, *WAITING)
    batch.kind = kind
    batch.status = ImportStatus.UPLOADED
    _record(db, "import_kind_chosen", batch, user, request)
    _advance(db, batch)
    return batch


def _tabular_importer(batch: ImportBatch) -> TabularImporter:
    """Only tables of a known kind wait for a mapping."""
    assert batch.kind
    importer = get_importer(batch.kind)
    assert isinstance(importer, TabularImporter)
    return importer


def preview(db: Session, batch_id: int, picks: Mapping[str, str] | None = None) -> ImportPreview:
    """Columns of the file with suggestions for the wizard.

    `picks` are columns the user has just chosen: the texts of a status column depend on it.
    """
    batch = get_batch(db, batch_id)
    _require_status(batch, ImportStatus.NEEDS_MAPPING)
    importer = _tabular_importer(batch)
    try:
        with mapping.open_tables(_file_of(batch), importer.fields) as source:
            page = describe_file(db, importer, source, picks or {})
    except ImportFailed as error:
        raise ApiError(422, error.code, **error.params) from error
    if batch.summary.get("code") == "looks_partial":
        page.options[FULL_SNAPSHOT] = False  # the careful answer
    return page


def submit_mapping(
    db: Session,
    batch_id: int,
    answer: ImportMappingIn,
    *,
    user: User | None = None,
    request: Request | None = None,
) -> ImportBatch:
    """Check and remember the wizard's answer; the batch is then ready to run."""
    batch = get_batch(db, batch_id, lock=True)
    _require_status(batch, ImportStatus.NEEDS_MAPPING)
    importer = _tabular_importer(batch)
    try:
        with mapping.open_tables(_file_of(batch), importer.fields) as source:
            headers = source.headers()
    except ImportFailed as error:
        raise ApiError(422, error.code, **error.params) from error
    mapping.check_columns(answer.columns, headers, importer.fields)
    # "Is it the whole list?" is answered only by somebody who was told how many people are missing, and with
    # other columns these would be others.
    was_asked = batch.summary.get("code") == "looks_partial"
    is_answer = was_asked and batch.mapping is not None and batch.mapping.columns == answer.columns
    batch.mapping = mapping.save_mapping(
        db,
        importer.kind,
        list(headers.values()),
        columns=answer.columns,
        values=mapping.check_values(answer.values, importer.fields),
        options=mapping.check_options(answer.options, importer.options),
        user_id=user.id if user else None,
    )
    batch.options = {**batch.mapping.options, CONFIRMED: is_answer}
    batch.status = ImportStatus.RUNNING
    batch.summary = {}
    options = batch.mapping.options
    _record(db, "import_mapped", batch, user, request, columns=answer.columns, options=options)
    return batch


# --- The job ----------------------------------------------------------------------------------------------


@contextmanager
def exclusive() -> Iterator[None]:
    """Waits for the running job and makes the next one wait: an import or services/recalculate.py."""
    with _one_at_a_time:
        yield


def exclude_other_processes(db: Session) -> None:
    """The same between processes, for example with the command line. Ends together with the transaction."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(select(func.pg_advisory_xact_lock(DATABASE_LOCK)))


def run_batch(session_factory: sessionmaker[Session], batch_id: int) -> None:
    """Import one accepted batch. Whatever goes wrong is written into the batch, not raised."""
    with exclusive(), session_factory() as db:
        batch = db.get(ImportBatch, batch_id)
        if batch is None or batch.status != ImportStatus.RUNNING:
            return
        batch.started_at = utc_now()
        db.commit()
        report = ImportReport()
        try:
            _import(db, batch, report)
            db.commit()
        except ImportQuestion as question:
            db.rollback()
            batch.status = ImportStatus.NEEDS_MAPPING
            batch.started_at = None
            batch.summary = {"code": question.code, "params": question.params}
            db.commit()
        except Exception as error:
            db.rollback()
            if not isinstance(error, ImportFailed):
                _log_unexpected(batch_id, error)
                error = ImportFailed("internal")
            _fail(db, batch, error, report)
            db.commit()


def _import(db: Session, batch: ImportBatch, report: ImportReport) -> None:
    """New rows, recalculated numbers and the result are one transaction: all of it or nothing."""
    exclude_other_processes(db)
    assert batch.kind  # no batch runs before its kind is known
    saved = batch.mapping
    ctx = ImportContext(
        db=db,
        batch=batch,
        path=_file_of(batch),
        dictionaries=load_dictionaries(db),
        settings=load_settings(db),
        mapping=ColumnMapping(saved.columns, saved.value_map) if saved else None,
        options=batch.options,
        report=report,
    )
    get_importer(batch.kind).run(ctx)
    if report.total == report.failed:
        # Nothing usable: a wrong column was chosen, or the file is empty. Keep what was there before.
        raise ImportFailed("all_rows_failed" if report.failed else "no_rows")
    pipeline.after_import(ctx)

    batch.rows_new, batch.rows_updated = report.new, report.updated
    batch.rows_skipped, batch.rows_error = report.skipped, report.failed
    batch.rows_total = report.total
    batch.errors = [error.as_json() for error in report.errors]
    batch.summary = report.summary
    _note_last_day(db, batch)
    _finish(batch, ImportStatus.DONE)
    counts = {"new": report.new, "updated": report.updated, "skipped": report.skipped, "error": report.failed}
    _record(db, "import_done", batch, batch.uploaded_by, None, **counts)


def _note_last_day(db: Session, batch: ImportBatch) -> None:
    """For services/importers/freshness.py. The last reading of a file counts: an earlier one had perhaps
    taken another column for the day."""
    assert batch.kind
    is_earlier = (
        ImportBatch.sha256 == batch.sha256,
        ImportBatch.kind == batch.kind,
        ImportBatch.id != batch.id,
    )
    for earlier in db.scalars(select(ImportBatch).where(*is_earlier)):
        earlier.options = {name: value for name, value in earlier.options.items() if name != DATA_UNTIL}
    if last_day := last_day_inside(batch.kind, batch.summary):
        batch.options = {**batch.options, DATA_UNTIL: last_day.isoformat()}


def _finish(batch: ImportBatch, status: ImportStatus) -> None:
    batch.status = status
    batch.finished_at = utc_now()
    if batch.stored_name and not get_settings().keep_uploads:
        _path(batch.stored_name).unlink(missing_ok=True)
        batch.stored_name = None


def _fail(db: Session, batch: ImportBatch, error: ImportFailed, report: ImportReport | None = None) -> None:
    if report:
        batch.rows_total = batch.rows_error = report.failed
        batch.errors = [row_error.as_json() for row_error in report.errors]
    batch.summary = {"code": error.code, "params": error.params}
    _finish(batch, ImportStatus.FAILED)
    _record(db, "import_failed", batch, batch.uploaded_by, None, code=error.code)


def _log_unexpected(batch_id: int, error: Exception) -> None:
    """Where the program failed, without the message: it may quote names and phones from the file."""
    places = "".join(traceback.format_tb(error.__traceback__))
    logger.error("Import %d failed with %s\n%s", batch_id, type(error).__name__, places)


def _record(
    db: Session, action: str, batch: ImportBatch, user: User | None, request: Request | None, **detail: object
) -> None:
    audit.record(
        db,
        action,
        user=user,
        request=request,
        object_type="import_batch",
        object_id=batch.id,
        kind=batch.kind,
        **detail,
    )


# --- Housekeeping -----------------------------------------------------------------------------------------


def on_startup(session_factory: sessionmaker[Session]) -> None:
    """To be called once when the application starts, before it accepts requests.

    The panel is one process. With several, a starting one would end the imports of the others.
    """
    with session_factory() as db:
        recover_interrupted(db)
        remove_leftovers(db)
        db.commit()


def recover_interrupted(db: Session) -> int:
    """Jobs live in the memory of the process: after a restart nobody will finish the running batches."""
    stuck = db.scalars(select(ImportBatch).where(ImportBatch.status == ImportStatus.RUNNING)).all()
    for batch in stuck:
        _fail(db, batch, ImportFailed("interrupted"))
    return len(stuck)


def remove_leftovers(db: Session) -> int:
    """Give up batches that nobody finished within a week. Deletes their files and files without a batch."""
    limit = utc_now() - LEFTOVER_AGE
    abandoned = db.scalars(
        select(ImportBatch).where(ImportBatch.status.in_(WAITING), ImportBatch.created_at < limit)
    ).all()
    for batch in abandoned:
        _fail(db, batch, ImportFailed("expired"))
    known = set(db.scalars(select(ImportBatch.stored_name).where(ImportBatch.stored_name.is_not(None))))
    for path in get_settings().uploads_dir.glob("*"):
        if _STORED_NAME.fullmatch(path.name) and path.name not in known:
            with suppress(FileNotFoundError):  # another upload is cleaning up at the same moment
                if path.stat().st_mtime < limit.timestamp():
                    path.unlink()
    return len(abandoned)
