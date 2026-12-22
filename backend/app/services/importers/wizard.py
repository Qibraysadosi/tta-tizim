"""What the column wizard shows for a waiting file: its columns, suggestions and texts that need a code."""

from __future__ import annotations

from collections.abc import Mapping
from itertools import islice

from sqlalchemy.orm import Session

from app.models import ImportMapping
from app.schemas.imports import ImportPreview, PreviewField, PreviewHeader, PreviewValue, PreviewValueField
from app.services.importers.mapping import (
    FileTables,
    TabularImporter,
    count_values,
    find_mapping,
    remembered_columns,
    remembered_values,
    suggest,
    suggest_code,
)
from app.services.importers.tabular import as_text

SAMPLES = 5
MAX_VALUES = 100  # a column with more different texts is no status


def describe_file(
    db: Session, importer: TabularImporter, source: FileTables, picks: Mapping[str, str]
) -> ImportPreview:
    """The wizard's page. `picks` are columns that the user has chosen on it so far: field -> header key."""
    headers, samples = source.headers(), source.samples()
    saved = find_mapping(db, importer.kind, headers.values())
    names = {spec.name for spec in importer.fields}
    columns = _suggested_columns(db, importer, source, saved) | {
        name: key for name, key in picks.items() if name in names and key in headers
    }
    return ImportPreview(
        kind=importer.kind,
        headers=[
            PreviewHeader(key=key, title=header.title, samples=list(map(as_text, samples[key][:SAMPLES])))
            for key, header in headers.items()
        ],
        fields=[
            PreviewField(
                name=spec.name,
                required=spec.required,
                kind=spec.kind,
                shared=spec.shared,
                suggested=columns.get(spec.name),
            )
            for spec in importer.fields
        ],
        value_fields=_value_fields(db, importer, source, columns),
        options={**importer.options, **(saved.options if saved else {})},
        saved_mapping=saved is not None,
    )


def _suggested_columns(
    db: Session, importer: TabularImporter, source: FileTables, saved: ImportMapping | None
) -> dict[str, str]:
    """The answer given for the same columns; else what is left of the latest answer, completed by guesses."""
    headers = source.headers()
    if saved:
        return {name: key for name, key in saved.columns.items() if key in headers}
    columns = remembered_columns(db, importer.kind, headers)
    open_fields = [spec for spec in importer.fields if spec.name not in columns]
    free = [header for key, header in headers.items() if key not in columns.values()]
    return columns | suggest(free, source.samples(), open_fields)


def _value_fields(
    db: Session, importer: TabularImporter, source: FileTables, columns: Mapping[str, str]
) -> list[PreviewValueField]:
    """Status columns with their texts: the remembered code, or else the one that the text suggests."""
    known = remembered_values(db, importer.kind)
    tables = source.mapped(columns)
    result = []
    for spec in importer.fields:
        if spec.kind != "status" or spec.name not in columns:
            continue
        answers = known.get(spec.name, {})
        values = [
            PreviewValue(
                raw=text.raw,
                count=text.count,
                suggested=answers.get(key) or suggest_code(spec, key),
                is_new=key not in answers,
            )
            for key, text in islice(count_values(tables, spec.name).items(), MAX_VALUES)
        ]
        header = columns[spec.name]
        result.append(
            PreviewValueField(field=spec.name, header=header, codes=list(spec.codes), values=values)
        )
    return result
