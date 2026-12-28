"""The list of the page "Lidlar" as an Excel file, to hand it over to the call centre (TZ 4.8, 4.10)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import BinaryIO

from app.core.clock import to_local
from app.schemas.leads import LeadLine
from app.services.exports import texts as t
from app.services.exports.formats import phones
from app.services.exports.xlsx import MOMENT, TEXT, Column, Value, write_long_table

COLUMNS = (
    Column(t.NUMBER, 8),
    Column(t.RECEIVED, 18, MOMENT),
    Column(t.FULL_NAME, 36, TEXT),
    Column(t.PHONE, 40, TEXT),
    Column(t.COURSE, 30, TEXT),
    Column(t.DISTRICT, 22, TEXT),
    Column(t.AGE, 9),
    Column(t.SOURCE, 18, TEXT),
    Column(t.STATUS, 14, TEXT),
    Column(t.OPERATOR, 20, TEXT),
    Column(t.FIRST_ANSWER, 18, MOMENT),
    Column(t.COMMENTS_COUNT, 16),
)


def write_leads(lines: Iterable[LeadLine], title: str, author: str, stream: BinaryIO) -> None:
    rows = (_values(number, line) for number, line in enumerate(lines, start=1))
    write_long_table(stream, t.LEADS, title, author, COLUMNS, rows)


def _values(number: int, line: LeadLine) -> Sequence[Value]:
    """In the order of the columns. What was not recognised stands there as it is written on the card."""
    return (
        number,
        _clock(line.received_at),
        line.full_name or line.excerpt,
        phones(line.phones),
        ", ".join(course.name for course in line.courses) or line.raw_course or None,
        line.district.name if line.district else line.raw_district or None,
        line.age,
        line.source.name,
        t.STATUS_NAMES[line.status],
        line.operator.name if line.operator else None,
        _clock(line.first_response_at),
        line.comments,
    )


def _clock(moment: datetime | None) -> datetime | None:
    """The clock of Tashkent as Excel wants it: a date it can sort, but it knows no time zones."""
    return to_local(moment).replace(tzinfo=None) if moment else None
