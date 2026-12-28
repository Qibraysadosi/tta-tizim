"""Bodies of the import endpoints. Codes of errors and statuses are translated by the frontend."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.enums import ImportKind, ImportStatus
from app.schemas.common import PLAIN_TEXT

FieldName = Annotated[str, StringConstraints(max_length=60, pattern=PLAIN_TEXT)]
HeaderKey = Annotated[str, StringConstraints(max_length=250, pattern=PLAIN_TEXT)]


class UploadForm(BaseModel):
    """The fields that accompany the file."""

    kind: ImportKind | None = Field(default=None, description="Guessed from the file when left out")
    force: bool = Field(default=False, description="Import the file even if it has been imported before")
    remap: bool = Field(default=False, description="Open the column wizard even if the columns are known")


class Uploader(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str


class ImportBatchOut(BaseModel):
    """One line of the import history."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: ImportKind | None = Field(description="null: not recognised, the user has to choose it")
    status: ImportStatus
    file_name: str
    file_size: int
    uploaded_by: Uploader | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    rows_total: int
    rows_new: int
    rows_updated: int
    rows_skipped: int
    rows_error: int
    summary: dict[str, Any] = Field(
        description="{code, params} of a failure or of the question that a waiting file raised; "
        "extra counters otherwise"
    )


class ImportUploadOut(ImportBatchOut):
    duplicate: bool = Field(description="This very file was imported earlier; the earlier batch is shown")


class ImportRowError(BaseModel):
    row: int | None
    column: str | None
    code: str
    params: dict[str, Any]


class ImportBatchDetail(ImportBatchOut):
    errors: list[ImportRowError]


class PreviewHeader(BaseModel):
    key: str
    title: str
    samples: list[str]


class PreviewField(BaseModel):
    name: str
    required: bool
    kind: str
    shared: bool = Field(description="May use a column that another field already uses")
    suggested: str | None = Field(description="Header key")


class PreviewValue(BaseModel):
    raw: str
    count: int
    suggested: str | None
    is_new: bool = Field(description="Not answered in any earlier import")


class PreviewValueField(BaseModel):
    """Texts of a status column, each of which needs a code."""

    field: str
    header: str
    codes: list[str]
    values: list[PreviewValue]


class ImportPreview(BaseModel):
    """What the column wizard shows."""

    kind: ImportKind
    headers: list[PreviewHeader]
    fields: list[PreviewField]
    value_fields: list[PreviewValueField]
    options: dict[str, bool | int]
    saved_mapping: bool = Field(
        description="The suggestions are the answer given for the same columns before"
    )

    def suggested_answer(self) -> ImportMappingIn:
        """What the user sends by agreeing with every suggestion."""
        return ImportMappingIn(
            columns={field.name: field.suggested for field in self.fields if field.suggested},
            values={
                field.field: {value.raw: value.suggested for value in field.values if value.suggested}
                for field in self.value_fields
            },
            options=self.options,
        )


class ImportMappingIn(BaseModel):
    """The user's answer in the column wizard."""

    columns: dict[FieldName, HeaderKey] = Field(max_length=100, description="field -> header key")
    values: dict[FieldName, dict[str, str]] = Field(
        default_factory=dict, max_length=20, description="field -> text from the file -> code"
    )
    options: dict[str, bool | int] = Field(default_factory=dict, max_length=20)


class ImportKindIn(BaseModel):
    kind: ImportKind


class SourceFreshness(BaseModel):
    """How old the data of a source are."""

    kind: ImportKind
    last_import_at: datetime | None
    data_until: date | None = Field(
        default=None, description="The last day that its files tell about; null: they do not tell it"
    )
    as_of: date | None = Field(
        default=None,
        description="Count the age from this day: an old export that was uploaded today is old data. "
        "null: never imported",
    )
    is_stale: bool = Field(description="Older than the limit in the settings, or never imported")
    limit_days: int
