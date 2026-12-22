"""Guesses the kind of an uploaded file from its content. In doubt it does not guess: the user is asked."""

from __future__ import annotations

import codecs
import re
from pathlib import Path

from app.models.enums import ImportKind
from app.services.importers.base import ImportFailed
from app.services.importers.files import MB, open_sheets
from app.services.importers.mapping import FileTables, TabularImporter, read_tables, suggest
from app.services.importers.registry import tabular_importers
from app.services.importers.telegram_reader import is_export
from app.services.normalize import normalize_text

Fit = tuple[int, int]  # number of tell-tale headers, number of recognised columns
NO_FIT: Fit = (0, 0)


def detect(path: Path) -> ImportKind | None:
    """The kind of the file, or None when it could be none or several of them."""
    if is_export(path):
        return ImportKind.TELEGRAM
    with path.open("rb") as source:
        if source.read(MB).removeprefix(codecs.BOM_UTF8).lstrip().startswith(b"{"):
            return None  # some other JSON file; the table reader would only call it broken

    with open_sheets(path) as sheets:
        sources = {importer: read_tables(sheets, importer.fields) for importer in tabular_importers()}
    if not any(source.tables for source in sources.values()):
        raise ImportFailed("header_not_found")
    fits = {importer.kind: _fit(source, importer) for importer, source in sources.items()}
    best = max(fits.values())
    kinds = [kind for kind, fit in fits.items() if fit == best]
    return kinds[0] if best != NO_FIT and len(kinds) == 1 else None


def _fit(source: FileTables, importer: TabularImporter) -> Fit:
    """How well the file matches what the importer declares; no fit without a marker or a required column."""
    headers = source.headers()
    known = suggest(headers.values(), source.samples(), importer.fields)
    if any(spec.required and spec.name not in known for spec in importer.fields):
        return NO_FIT
    titles = [text for table in source.tables for text in (table.name, *table.titles)]
    texts = [*headers, *map(normalize_text, titles)]
    markers = sum(any(re.search(pattern, text) for text in texts) for pattern in importer.marker)
    return (markers, len(known)) if markers else NO_FIT
