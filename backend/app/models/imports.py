"""Import history and remembered column mappings."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedMixin, JsonType, code_column
from app.models.enums import ImportKind, ImportStatus
from app.models.people import User


class ImportMapping(CreatedMixin, Base):
    """Answer of the column-mapping wizard, reused when a file with the same headers arrives again."""

    __tablename__ = "import_mappings"
    __table_args__ = (UniqueConstraint("kind", "signature"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[ImportKind] = mapped_column(code_column(ImportKind))
    signature: Mapped[str] = mapped_column(String(64))
    headers: Mapped[list[str]] = mapped_column(default=list)
    columns: Mapped[dict[str, Any]] = mapped_column(default=dict)
    value_map: Mapped[dict[str, Any]] = mapped_column(default=dict)
    options: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    last_used_at: Mapped[datetime | None]


class ImportBatch(CreatedMixin, Base):
    """One uploaded file and what happened to its rows."""

    __tablename__ = "import_batches"
    __table_args__ = (Index("ix_import_batches_kind_created_at", "kind", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # None until the user says what an unrecognised file is.
    kind: Mapped[ImportKind | None] = mapped_column(code_column(ImportKind))
    status: Mapped[ImportStatus] = mapped_column(code_column(ImportStatus), default=ImportStatus.UPLOADED)
    file_name: Mapped[str] = mapped_column(String(255))
    file_size: Mapped[int] = mapped_column(default=0)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    # Relative to the uploads directory; cleared once the file has been removed.
    stored_name: Mapped[str | None] = mapped_column(String(120))
    uploaded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    mapping_id: Mapped[int | None] = mapped_column(ForeignKey("import_mappings.id", ondelete="SET NULL"))
    options: Mapped[dict[str, Any]] = mapped_column(default=dict)
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
    rows_total: Mapped[int] = mapped_column(default=0)
    rows_new: Mapped[int] = mapped_column(default=0)
    rows_updated: Mapped[int] = mapped_column(default=0)
    rows_skipped: Mapped[int] = mapped_column(default=0)
    rows_error: Mapped[int] = mapped_column(default=0)
    # Row problems (capped) as {row, column, code, params}; never contains whole personal records.
    errors: Mapped[list[Any]] = mapped_column(JsonType, default=list)
    # Fatal reason when status is `failed`, extra counters otherwise.
    summary: Mapped[dict[str, Any]] = mapped_column(default=dict)

    uploaded_by: Mapped[User | None] = relationship()
    mapping: Mapped[ImportMapping | None] = relationship()
