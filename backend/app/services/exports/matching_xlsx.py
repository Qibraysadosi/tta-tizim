"""The table "is this person in the voucher system?" as an Excel file: six columns, nothing else (TZ 4.6)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import BinaryIO

from app.models.enums import MatchFlag
from app.schemas.matching import MatchOut, MatchRow
from app.services.exports import look
from app.services.exports import texts as t
from app.services.exports.formats import phones
from app.services.exports.xlsx import TEXT, Column, write_long_table

WIDTHS = {t.FULL_NAME: 42, t.PHONE: 40, t.COURSE: 36, t.ANSWER: 14, t.RULE: 22, t.MARK: 38}
COLUMNS = tuple(Column(title, width, TEXT) for title, width in WIDTHS.items())
COLORS = {(t.ANSWER, t.FOUND): look.SUCCESS, (t.ANSWER, t.NOT_FOUND): look.DANGER}


def write_matching(rows: Iterable[MatchRow], title: str, author: str, stream: BinaryIO) -> None:
    write_long_table(stream, t.MATCHING, title, author, COLUMNS, map(_values, rows), COLORS)


def _values(row: MatchRow) -> Sequence[str]:
    courses = ", ".join(course.name for course in row.courses)
    return (
        row.full_name or row.raw_name or t.DASH,
        phones(row.phones),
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
