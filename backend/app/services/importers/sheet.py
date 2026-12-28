"""The "Kursga yozilganlar" sheet: people put down for a course, kept by hand in Google Sheets (TZ 2.3).

The sheet has no row numbers of its own, so a row is recognised by who it is about: the name key, the first
phone and the course. A new upload therefore updates a corrected name or note and never doubles a person.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

from sqlalchemy import ColumnElement

from app.models import SheetEnrollment
from app.models.enums import ImportKind
from app.services.importers.base import ImportContext
from app.services.importers.mapping import FieldSpec, MappedTable, TabularImporter, open_mapped
from app.services.importers.snapshot import FULL_SNAPSHOT, Values, leave_out, upsert
from app.services.importers.tabular import Record
from app.services.normalize import ParsedName, PhoneValue, normalize_text, parse_name, split_phones


class SheetImporter(TabularImporter):
    kind = ImportKind.SHEET
    fields = (
        FieldSpec(
            "name",
            (
                r"\bf ?i ?(sh|o)\b",
                r"familiya.*\bism|\bism.*familiya",
                r"\bism|\bimya\b",
                r"familiya|\bname\b",
            ),
            required=True,
        ),
        FieldSpec(
            "phone", (r"telefon|\bphone", r"\btel\b|\bmobil", r"\braqam|\bnomer|\baloqa"), kind="phone"
        ),
        FieldSpec("course", (r"tanlagan kurs", r"\bkurs|\bcourse", r"yonalish|\bkasb|mutaxassislik")),
        FieldSpec(
            "note",
            (r"vaucher.*izoh|izoh.*vaucher", r"\bizoh|primechani|kommentari|\bnote|\bcomment", r"vaucher"),
        ),
    )
    marker = (r"tanlagan kurs", r"\bizoh|primechani|kommentari", r"kursga yozil")
    options = {FULL_SNAPSHOT: True}

    def run(self, ctx: ImportContext) -> None:
        # A sheet of names and phones without courses is somebody else's list, for example of the staff.
        chosen = ctx.mapping.columns if ctx.mapping else {}
        needed = [name for name in ("name", "course") if name in chosen]
        with open_mapped(ctx, self.fields) as source:
            tables = [table for table in source.tables if table.has(*needed)]
            sheets = [table.name for table in tables]
            skipped = [*source.unreadable, *(t.name for t in source.tables if t.name not in sheets)]
            rows = _read(ctx, tables)
        replaces = _replaced_by(sheets, skipped)
        in_sight = SheetEnrollment.sheet_name.not_in(skipped)
        missing = upsert(ctx, SheetEnrollment, rows, place=("sheet_name", "row_number"), within=in_sight)
        ctx.report.summary |= {
            "sheets": sheets,
            "skipped_sheets": skipped,
            **leave_out(ctx, SheetEnrollment, missing, replaces=replaces),
        }


def _replaced_by(sheets: Sequence[str], skipped: Sequence[str]) -> ColumnElement[bool]:
    """The stored rows that this file speaks for.

    A CSV file is a single sheet without a name, so it says nothing about the named sheets of a workbook.
    People of a sheet that could not be read this time are not gone either, they are only out of sight.
    """
    if sheets == [""]:
        return SheetEnrollment.sheet_name == ""
    return SheetEnrollment.sheet_name.not_in(skipped)


def _read(ctx: ImportContext, tables: Sequence[MappedTable]) -> dict[str, Values]:
    """Rows of all sheets by row key. A person written down twice is kept once, with the first note given."""
    report = ctx.report
    counts = {"repeated_rows": 0, "invalid_phones": 0, "unknown_courses": 0}
    rows: dict[str, Values] = {}
    for table in tables:
        for record in table.records():
            name = parse_name(record.text("name"))
            phones = split_phones(record.text("phone"))
            if not name.key and not phones:
                report.fail(record.row, "no_name_and_phone", sheet=table.name)
                continue
            key = _row_key(name, phones, record.text("course"))
            if key in rows:
                rows[key]["voucher_note"] = rows[key]["voucher_note"] or record.text("note") or None
                counts["repeated_rows"] += 1
                report.skipped += 1
                continue
            if not name.key:
                report.note(record.row, "name_unreadable", "name", sheet=table.name)
            if not all(phone.is_valid for phone in phones):
                counts["invalid_phones"] += 1
                report.note(record.row, "phone_invalid", "phone", sheet=table.name)
            courses = ctx.dictionaries.courses.find_all(record.text("course"))
            counts["unknown_courses"] += bool(courses.unknown)
            rows[key] = _values(table.name, record, name, phones, courses.ids)
    report.summary |= counts
    return rows


def _row_key(name: ParsedName, phones: Sequence[PhoneValue], course: str) -> str:
    phone = next((phone.e164 for phone in phones if phone.e164), phones[0].raw if phones else "")
    parts = (name.key or name.raw.lower(), phone, normalize_text(course))
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def _values(
    sheet: str, record: Record, name: ParsedName, phones: Sequence[PhoneValue], course_ids: Sequence[int]
) -> Values:
    return {
        "sheet_name": sheet,
        "row_number": record.row,
        "raw_name": name.raw,
        "full_name": name.full_name,
        "last_name": name.last,
        "first_name": name.first,
        "middle_name": name.middle,
        "name_key": name.key,
        "name_level": name.level,
        "raw_phone": record.text("phone"),
        "phones": [phone.e164 for phone in phones if phone.e164],
        "raw_course": record.text("course") or None,
        "course_id": course_ids[0] if course_ids else None,
        "extra_course_ids": list(course_ids[1:]),
        "voucher_note": record.text("note") or None,
        "is_active": True,
    }
