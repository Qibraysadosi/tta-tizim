"""The table "is this person in the voucher system?" as an Excel file: six columns, nothing else (TZ 4.6)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import BinaryIO

from openpyxl.cell import Cell, WriteOnlyCell
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.models.enums import MatchFlag
from app.schemas.matching import MatchOut, MatchRow
from app.services.exports import look
from app.services.exports import texts as t
from app.services.exports.xlsx import Emphasis, named_style, new_book, prepare_print, put
from app.services.normalize import format_phone

WIDTHS = {t.FULL_NAME: 42, t.PHONE: 40, t.COURSE: 36, t.ANSWER: 14, t.RULE: 22, t.MARK: 38}
_E164 = re.compile(r"\+998\d{9}")


def write_matching(rows: Iterable[MatchRow], title: str, author: str, stream: BinaryIO) -> None:
    """The rows go to the file one by one, because there can be tens of thousands of them."""
    book = new_book(title, author, write_only=True)
    header = named_style(book, "tta-header", Emphasis.HEADER)
    plain = named_style(book, "tta-text", Emphasis.PLAIN)
    colored = {
        (t.ANSWER, t.FOUND): named_style(book, "tta-found", Emphasis.PLAIN, look.SUCCESS),
        (t.ANSWER, t.NOT_FOUND): named_style(book, "tta-not-found", Emphasis.PLAIN, look.DANGER),
    }
    sheet: Worksheet = book.create_sheet(t.MATCHING)
    for position, width in enumerate(WIDTHS.values(), start=1):
        sheet.column_dimensions[get_column_letter(position)].width = width
    sheet.freeze_panes = "B2"
    sheet.print_title_rows = "1:1"
    prepare_print(sheet, title)

    def styled(value: str, style: str) -> Cell:
        cell = WriteOnlyCell(sheet)
        put(cell, value)
        cell.style = style
        return cell

    sheet.append([styled(column, header) for column in WIDTHS])
    count = 0
    for row in rows:
        cells = zip(WIDTHS, _values(row), strict=True)
        sheet.append([styled(value, colored.get((column, value), plain)) for column, value in cells])
        count += 1
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(WIDTHS))}{count + 1}"
    book.save(stream)


def _values(row: MatchRow) -> Sequence[str]:
    courses = ", ".join(course.name for course in row.courses)
    return (
        row.full_name or row.raw_name or t.DASH,
        ", ".join(format_phone(p) if _E164.fullmatch(p) else p for p in row.phones) or t.DASH,
        courses or row.raw_course or t.DASH,
        *_answer(row.match),
    )


def _answer(match: MatchOut | None) -> tuple[str, str, str]:
    """bor / yo'q, the rule and the marks; a dash as long as there is no voucher list to compare with."""
    if match is None:
        return t.DASH, "", ""
    is_shown = {
        MatchFlag.CHECK: match.to_check,
        MatchFlag.MULTIPLE: match.is_found and MatchFlag.MULTIPLE in match.flags,
        MatchFlag.NO_NAME: MatchFlag.NO_NAME in match.flags,
    }
    marks = ", ".join(t.MARKS[flag] for flag, shown in is_shown.items() if shown)
    rule = f"{match.rule} {t.COMPARED[match.rule]}" if match.rule else ""
    return t.FOUND if match.is_found else t.NOT_FOUND, rule, marks
