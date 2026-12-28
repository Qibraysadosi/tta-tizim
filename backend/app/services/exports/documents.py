"""The kinds of documents: what goes into each of them and how its file is called (TZ 4.10)."""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterator
from dataclasses import dataclass, replace
from datetime import date
from functools import partial
from typing import BinaryIO, TypeVar

from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.core.clock import local_today
from app.models.enums import ReportKind
from app.schemas.common import Page, PageQuery
from app.schemas.leads import LeadLine, LeadSearch
from app.schemas.matching import MatchRow, MatchSearch, MatchSubject
from app.services.app_settings import load_settings
from app.services.exports import texts as t
from app.services.exports.excel import write_period_report
from app.services.exports.formats import month, numeric_day, period
from app.services.exports.leads_xlsx import write_leads
from app.services.exports.matching_xlsx import write_matching
from app.services.exports.pdf import write_daily_summary
from app.services.exports.report_data import load_daily_summary, load_period_report, organization_name
from app.services.exports.tabel_docx import district_line, write_tabel
from app.services.lead_queries import district_names, find_lead_lines, find_matches
from app.services.metrics.filters import Filters
from app.services.metrics.tabel import TabelData, month_table

MAX_DAYS = {ReportKind.WEEKLY_XLSX: 7, ReportKind.MONTHLY_XLSX: 31}
TITLES = {ReportKind.WEEKLY_XLSX: t.WEEKLY, ReportKind.MONTHLY_XLSX: t.MONTHLY}
MAX_ROWS = 50_000  # of a table of people: about half a minute of work
ROWS_AT_ONCE = 5_000

Row = TypeVar("Row", LeadLine, MatchRow)


@dataclass(frozen=True, slots=True)
class Document:
    """A document that is ready to be written."""

    file_name: str
    first_day: date | None  # None: the document is not about a period
    last_day: date | None
    write: Callable[[BinaryIO], None]


def daily_summary(db: Session, day: date) -> Document:
    if day > local_today():
        raise ApiError(422, "period_in_future")
    summary = load_daily_summary(db, day, load_settings(db))
    name = f"{t.DAILY} {numeric_day(day)}.pdf"
    return Document(name, day, day, partial(write_daily_summary, summary))


def period_report(db: Session, kind: ReportKind, filters: Filters) -> Document:
    """A week or a month. One that is not over ends today: zeros for days to come would spoil every chart."""
    if filters.days > MAX_DAYS[kind]:
        raise ApiError(422, "period_too_long", max_days=MAX_DAYS[kind])
    today = local_today()
    if filters.first > today:
        raise ApiError(422, "period_in_future")
    filters = replace(filters, last=min(filters.last, today))
    report = load_period_report(db, filters, load_settings(db))
    title = TITLES[kind]
    name = f"{title} {_days(filters)}{_filtered(filters)}.xlsx"
    return Document(name, filters.first, filters.last, partial(write_period_report, report, title))


def leads_table(db: Session, filters: Filters, search: LeadSearch, *, full_phones: bool) -> Document:
    """The list of the page "Lidlar" as it is on the screen, all pages of it."""

    def ask(paging: PageQuery) -> Page[LeadLine]:
        return find_lead_lines(db, filters, search, load_settings(db), paging, full_phones=full_phones)

    rows = _all_pages(ask)
    chosen = {
        name for name, field in LeadSearch.model_fields.items() if getattr(search, name) != field.default
    }
    what = t.LEADS
    if search.neglected:  # the list that is handed over most often: its file says so itself
        what = t.NEGLECTED
        chosen.remove("neglected")
    title = f"{what}, {period(filters.first, filters.last)}"
    name = f"{what} {_days(filters)}{_filtered(filters, is_searched=bool(chosen))}.xlsx"
    write = partial(write_leads, rows, title, organization_name(db))
    return Document(name, filters.first, filters.last, write)


def matching_table(db: Session, filters: Filters, search: MatchSearch, *, full_phones: bool) -> Document:
    """Everybody the page would show with these filters."""

    def ask(paging: PageQuery) -> Page[MatchRow]:
        return find_matches(db, filters, search, load_settings(db).matching, paging, full_phones=full_phones)

    rows = _all_pages(ask)
    is_searched = bool(search.q or search.result or search.rule)
    organization = organization_name(db)
    if search.subject == MatchSubject.SHEET:
        # The sheet is as it was uploaded last: it knows no dates, and of the filters only the course.
        title = f"{t.MATCHING}, {t.ENROLLED}"
        only_courses = Filters(filters.first, filters.last, course_ids=filters.course_ids)
        name = f"{title} {numeric_day(local_today())}{_filtered(only_courses, is_searched=is_searched)}.xlsx"
        return Document(name, None, None, partial(write_matching, rows, title, organization))
    title = f"{t.MATCHING}, {period(filters.first, filters.last)}"
    name = f"{t.MATCHING} {_days(filters)}{_filtered(filters, is_searched=is_searched)}.xlsx"
    write = partial(write_matching, rows, title, organization)
    return Document(name, filters.first, filters.last, write)


def _all_pages(ask: Callable[[PageQuery], Page[Row]]) -> Iterator[Row]:
    """The rows of a list from its first page to the last. An empty or too long list is refused at once."""

    def read(number: int) -> Page[Row]:
        # The size of a page is only limited for requests from outside, hence no validation here.
        return ask(PageQuery.model_construct(page=number, page_size=ROWS_AT_ONCE))

    first_page = read(1)
    if not first_page.total:
        raise ApiError(422, "report_empty")
    if first_page.total > MAX_ROWS:
        raise ApiError(422, "report_too_large", max_rows=MAX_ROWS)

    def rows() -> Iterator[Row]:
        """Leads that arrive meanwhile push the others to the next page: these must not stand there twice."""
        seen: set[int] = set()
        page = first_page
        while True:
            yield from (row for row in page.items if row.id not in seen)
            seen.update(row.id for row in page.items)
            if len(page.items) < ROWS_AT_ONCE:
                return
            page = read(page.page + 1)

    return rows()


def attendance_sheet(db: Session, year: int, its_month: int, district_ids: Collection[int]) -> Document:
    data, names = month_table(db, year, its_month, district_ids), district_names(db)
    if not data.rows:
        raise ApiError(422, "report_empty")
    if not district_ids:
        where = t.FILE_ALL_DISTRICTS
    elif len(district_ids) > 1:
        where = t.FILE_DISTRICTS.format(count=len(district_ids))
    else:
        where = _safe(district_line({i: names[i] for i in district_ids if i in names}, district_ids))
    first, last = data.days[0].day, data.days[-1].day
    as_of = _last_filled_day(data) if local_today() <= last else None
    signers, districts = load_settings(db).tabel, district_line(names, district_ids)
    write = partial(write_tabel, data, as_of, districts, signers, organization_name(db))
    return Document(f"{t.TABEL} {month(year, its_month)}, {where}.docx", first, last, write)


def _last_filled_day(data: TabelData) -> date:
    """The latest day that anybody has hours for, 0 included, like on the page (frontend, SheetCard.tsx)."""
    rows = (zip(data.days, row.hours, strict=True) for row in data.rows)
    return max(day.day for cells in rows for day, hours in cells if hours is not None)


# ----------------------------------------------------------------------------------------------- file names
def _days(filters: Filters) -> str:
    return f"{numeric_day(filters.first)}-{numeric_day(filters.last)}"


def _filtered(filters: Filters, *, is_searched: bool = False) -> str:
    """A file about one course must not pass for the whole centre after it was sent on."""
    ids = (filters.course_ids, filters.district_ids, filters.source_ids, filters.operator_ids)
    return f", {t.FILTERED}" if is_searched or any(ids) else ""


def _safe(name: str) -> str:
    """A name from the dictionary, without what the file systems of phones and computers do not like."""
    return re.sub(r"[^\w '()-]", "", name)
