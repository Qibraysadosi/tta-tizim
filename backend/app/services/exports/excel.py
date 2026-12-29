"""The weekly and the monthly report: one Excel workbook, a sheet for every question (TZ 2.9, 4.10).

All cells hold values and never formulas: phones and messengers show a file without calculating it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Sequence
from datetime import timedelta
from decimal import Decimal
from typing import BinaryIO, TypeVar

from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from app.models.enums import LeadStatus
from app.services.exports import look
from app.services.exports import texts as t
from app.services.exports.charts import daily_chart, ranking_chart
from app.services.exports.formats import currency_sign, moment, money, number, period, short_period, weekday
from app.services.exports.report_data import GroupRow, PeriodNumbers, PeriodReport, label
from app.services.exports.xlsx import (
    COUNT,
    DAY,
    DURATION,
    GROWTH,
    POINTS,
    SHARE,
    TEXT,
    Column,
    Emphasis,
    SheetWriter,
    Value,
    fill,
    money_format,
    name_width,
    new_book,
    prepare_print,
)
from app.services.metrics.coverage import Coverage, CoverageGroup
from app.services.metrics.exam import ExamMark
from app.services.metrics.filters import Filters, change
from app.services.metrics.funnel import FunnelGroup
from app.services.metrics.leads import Durations, LeadCounts, StatusCounts
from app.services.metrics.operators import Work

SECONDS_PER_DAY = 86_400  # Excel counts time in days
SATURDAY = 5
COMPARABLE_DAYS = 7  # shorter periods differ by chance (QARORLAR 56)
MAX_BARS = 12  # more courses than that would not be readable in a chart; the table has them all

STATUS_COLUMNS = [Column(name, 12, group=t.STATUSES) for name in t.STATUS_NAMES.values()]

Keyed = TypeVar("Keyed", CoverageGroup, FunnelGroup)


def write_period_report(report: PeriodReport, title: str, stream: BinaryIO) -> None:
    filters = report.heading.filters
    title_with_period = f"{title}, {period(filters.first, filters.last)}"
    book = new_book(title_with_period, report.heading.organization)
    summary = _summary_sheet(book, report, title)
    days = _days_sheet(book, report)
    _operators_sheet(book, report)
    courses = _courses_sheet(book, report)
    _districts_sheet(book, report)
    _funnel_sheet(book, report)
    _coverage_sheet(book, report)
    if report.current.counts:
        _add_charts(summary, days, courses, report)
    for sheet in book.worksheets:
        prepare_print(
            sheet, f"{title_with_period} · {sheet.title}", landscape=sheet.title != t.SHEET_COVERAGE
        )
    summary.page_setup.fitToHeight = 1
    book.save(stream)


def _add_charts(summary: Worksheet, days: SheetWriter, courses: SheetWriter, report: PeriodReport) -> None:
    """Beside the main indicators: when the leads came, and for what."""
    keladi = t.STATUS_NAMES[LeadStatus.KELADI]
    colors = {t.LEADS: look.SERIES, keladi: look.STATUS_MARKS[LeadStatus.KELADI]}
    by_day = daily_chart(t.CHART_DAYS, days.sheet, range(days.body, days.body + len(report.days)), colors)
    by_day.width, by_day.height = 18, 9.5  # centimetres
    summary.add_chart(by_day, "F1")
    if report.courses:
        rows = range(courses.body, courses.body + min(len(report.courses), MAX_BARS))
        by_course = ranking_chart(t.CHART_COURSES, courses.sheet, rows, t.LEADS)
        by_course.width, by_course.height = 18, 10
        summary.add_chart(by_course, "F21")


# ------------------------------------------------------------------------------------------- «Xulosa»
Line = tuple[str, str, float | None]  # title, number format, value


def _summary_sheet(book: Workbook, report: PeriodReport, title: str) -> Worksheet:
    """The main indicators, the previous period beside them."""
    page, heading = SheetWriter(book, t.SHEET_SUMMARY), report.heading
    filters, before = heading.filters, heading.filters.previous()
    page.text(title, size=18, bold=True, color=look.ACCENT)
    page.text(heading.organization, size=13, bold=True, color=look.INK)
    page.text(t.PERIOD.format(period=period(filters.first, filters.last)))
    page.text(t.PREVIOUS_PERIOD.format(period=period(before.first, before.last)))
    page.text(t.AS_OF.format(moment=moment(heading.as_of)))
    columns = [
        Column(t.INDICATOR, 47, TEXT),
        Column(f"{t.THIS_PERIOD}\n{short_period(filters.first, filters.last)}", 22),
        Column(f"{t.BEFORE}\n{short_period(before.first, before.last)}", 22),
        Column(t.CHANGE, 14),
    ]
    if chosen := heading.chosen_filters():
        page.paragraph(t.FILTERS.format(filters=chosen), columns)
    for warning in _warnings(report):
        page.text(warning, bold=True, color=look.WARN)
    page.row += 1
    page.header(columns)
    page.set_widths(columns)
    currencies = sorted({costs.currency for n in (report.current, report.previous) for costs in n.ads.costs})
    ad_days, hidden = _ad_days(report.current, filters), _not_compared(report)
    sections: dict[str, Callable[[PeriodNumbers], list[Line]]] = {
        t.LEADS_SECTION: lambda numbers: _lead_lines(numbers, report.neglect_hours),
        t.STATUSES: _status_lines,
        t.RESPONSE: _response_lines,
        t.VOUCHERS: _voucher_lines,
        t.ADS_PARTLY.format(period=ad_days) if ad_days else t.ADS: lambda n: _ad_lines(n, currencies),
    }
    for section, lines_of in sections.items():
        page.section(columns, section)
        for now, earlier in zip(lines_of(report.current), lines_of(report.previous), strict=True):
            _compare(page, now, earlier, is_compared=report.heading.is_complete and now[0] not in hidden)
    page.section(columns, t.STUDENTS)
    for name, students in _student_lines(report):
        page.line(columns, [name, students, "", ""])
    page.notes(*_summary_notes(report))
    return page.sheet


def _not_compared(report: PeriodReport) -> frozenset[str]:
    """Advertising is compared like on the page "Reklama" (QARORLAR 56): never the price of a voucher, prices
    only from a week on, and the sum only when the reports cover every day of both periods.
    """
    filters = report.heading.filters
    hidden = {t.PER_VOUCHER}
    if filters.days < COMPARABLE_DAYS:
        hidden |= {t.SPEND, t.PER_LEAD, t.PER_KELADI}
    if _ad_days(report.current, filters) or _ad_days(report.previous, filters.previous()):
        hidden.add(t.SPEND)
    return frozenset(hidden)


def _compare(page: SheetWriter, now: Line, earlier: Line, *, is_compared: bool = True) -> None:
    """Shares are compared in percentage points, all other numbers by their growth (docs/KORSATKICHLAR.md)."""
    title, number_format, value = now
    before = earlier[2]
    if number_format == SHARE:
        growth = None if value is None or before is None else round((value - before) * 100, 1) or 0
    else:
        growth = change(value, before)
    if not is_compared:
        growth = None
    growth_format = POINTS if number_format == SHARE else GROWTH
    cells = ((title, TEXT), (value, number_format), (before, number_format), (growth, growth_format))
    for position, (content, its_format) in enumerate(cells, start=1):
        fill(page.cell(position), content, its_format)
    page.row += 1


def _growth(report: PeriodReport, count: int | None, before: int | None) -> float | None:
    """Unknown while the period is not over: half a day beside a whole one would look like a collapse."""
    return change(count, before) if report.heading.is_complete else None


def _lead_lines(numbers: PeriodNumbers, neglect_hours: float) -> list[Line]:
    counts, neglected = numbers.counts, numbers.neglected
    return [
        (t.LEADS, COUNT, counts.leads if counts else None),
        (t.PERSONS, COUNT, counts.persons if counts else None),
        (t.PROCESSED, COUNT, counts.processed if counts else None),
        (t.PROCESSED_SHARE, SHARE, numbers.processed_share),
        (
            t.NEGLECTED_LONG.format(hours=number(neglect_hours, 1)),
            COUNT,
            neglected.count if neglected else None,
        ),
    ]


def _status_lines(numbers: PeriodNumbers) -> list[Line]:
    values = _statuses(numbers.counts.statuses if numbers.counts else None)
    return [(name, COUNT, value) for name, value in zip(t.STATUS_NAMES.values(), values, strict=True)]


def _response_lines(numbers: PeriodNumbers) -> list[Line]:
    is_known = numbers.counts is not None and numbers.counts.processed is not None
    times = {t.WORKING_TIME: numbers.response.working, t.CALENDAR_TIME: numbers.response.calendar}
    return [
        *(
            (t.RESPONSE_IN.format(measure=measure, time=time), DURATION, _days(seconds))
            for time, durations in times.items()
            for measure, seconds in ((t.MEDIAN, durations.median), (t.P90, durations.p90))
        ),
        (t.ANSWERED, COUNT, numbers.response.leads if is_known else None),
    ]


def _voucher_lines(numbers: PeriodNumbers) -> list[Line]:
    coverage = numbers.coverage
    return [
        (t.IN_VOUCHER, COUNT, coverage.found if coverage else None),
        (t.COVERAGE, SHARE, coverage.found_share if coverage else None),
        (t.TO_CHECK, COUNT, coverage.to_check if coverage else None),
        (t.SEVERAL, COUNT, coverage.several if coverage else None),
    ]


def _ad_lines(numbers: PeriodNumbers, currencies: Sequence[str]) -> list[Line]:
    by_currency = {costs.currency: costs for costs in numbers.ads.costs}
    lines: list[Line] = []
    for currency in currencies or [""]:
        costs, number_format = by_currency.get(currency), money_format(currency)
        amounts: dict[str, Decimal | None] = {
            t.SPEND: costs.spend if costs else None,
            t.PER_LEAD: costs.per_lead if costs else None,
            t.PER_KELADI: costs.per_keladi if costs else None,
            t.PER_VOUCHER: costs.per_voucher if costs else None,
        }
        lines += [
            (title, number_format, None if amount is None else float(amount))
            for title, amount in amounts.items()
        ]
    return lines


def _ad_days(numbers: PeriodNumbers, filters: Filters) -> str | None:
    """The days the costs are about, when these are not all days of the period."""
    first, last, gaps = numbers.ads.first_day, numbers.ads.last_day, numbers.ads.gaps
    if not first or not last or (not gaps and (first, last) == (filters.first, filters.last)):
        return None
    starts = [first, *(gap.last_day + timedelta(days=1) for gap in gaps)]
    ends = [*(gap.first_day - timedelta(days=1) for gap in gaps), last]
    return ", ".join(short_period(start, end) for start, end in zip(starts, ends, strict=True))


def _student_lines(report: PeriodReport) -> list[tuple[str, int | None]]:
    exam = report.exam
    marks = [student.mark for student in exam.at_risk] if exam else []
    return [
        (t.NOT_ADMITTED, len(exam.not_admitted) if exam else None),
        (t.IMPOSSIBLE, marks.count(ExamMark.IMPOSSIBLE) if exam else None),
        (t.PACE, marks.count(ExamMark.PACE) if exam else None),
    ]


def _warnings(report: PeriodReport) -> Iterator[str]:
    """What has to be read before the numbers."""
    if report.current.counts is None:
        yield t.NOTHING_ARRIVED
    elif not report.heading.is_complete:
        yield t.NOT_COMPLETE


def _summary_notes(report: PeriodReport) -> Iterator[str]:
    """Why some numbers are missing, and what the others cover."""
    filters, reason = report.heading.filters, report.current.ads.reason
    if report.heading.as_of and not report.heading.is_complete:
        yield t.NOT_COMPARED
    if (neglected := report.current.neglected) and neglected.unknown:
        yield t.ANSWERS_UNTIL.format(moment=moment(neglected.as_of), count=number(neglected.unknown))
    elif report.current.counts and not report.has_work:
        yield t.NO_WORK
    if filters.operator_ids:
        yield t.OPERATOR_FILTER_NOTE
    if report.current.coverage and report.current.coverage.found is None:
        yield t.NO_VOUCHER_LIST
    if reason:
        yield t.NO_SPEND[reason]
    if days := _ad_days(report.current, filters):
        yield t.ADS_NOTE.format(period=days)
    if days := _ad_days(report.previous, filters.previous()):
        yield t.ADS_NOTE_BEFORE.format(period=days)
    yield t.EXAM_NOTE.format(days=report.recent_days)
    if filters.district_ids or filters.source_ids or filters.operator_ids:
        yield t.EXAM_COURSE_ONLY
    yield t.CREATED.format(moment=moment(report.heading.created_at))


# ------------------------------------------------------------------------------------------- the other sheets
def _days_sheet(book: Workbook, report: PeriodReport) -> SheetWriter:
    page, everybody = SheetWriter(book, t.SHEET_DAYS), not report.heading.filters.operator_ids
    counts, coverage = report.current.counts, report.current.coverage
    if counts is None:
        page.text(t.NOTHING_ARRIVED)
        return page
    spend = {(day.day, day.currency): day.spend for day in report.spend}
    currencies = sorted({currency for _day, currency in spend})
    spent = {costs.currency: costs.spend for costs in report.current.ads.costs}
    columns = [
        Column(t.DAY_COLUMN, 12, DAY),
        Column(t.WEEKDAY, 13, TEXT),
        Column(t.LEADS, 9),
        Column(t.FIRST_TIME, 10),
        Column(t.PROCESSED, 10),
        Column(t.PROCESSED_SHARE, 11, SHARE),
        *STATUS_COLUMNS,
        Column(t.IN_VOUCHER, 11),
        *(
            Column(_spend_title(currency), _spend_width(spent[currency], currency), money_format(currency))
            for currency in currencies
        ),
    ]
    page.header(columns)
    page.set_widths(columns)
    for day in report.days:
        values = [
            day.day,
            weekday(day.day),
            day.leads,
            day.first_time,
            day.processed,
            day.processed_share if everybody else None,
            *_statuses(day.statuses),
            day.in_voucher,
            *(spend[day.day, currency] for currency in currencies),
        ]
        page.line(columns, values, Emphasis.QUIET if day.day.weekday() >= SATURDAY else Emphasis.PLAIN)
    totals = [
        t.TOTAL,
        "",
        counts.leads,
        sum(day.first_time for day in report.days),
        counts.processed,
        report.current.processed_share,
        *_statuses(counts.statuses),
        coverage.found if coverage else None,
        *(spent[currency] for currency in currencies),
    ]
    page.line(columns, totals, Emphasis.TOTAL)
    page.freeze_titles()
    page.add_filter(columns, len(report.days))
    ad_days = _ad_days(report.current, report.heading.filters)  # the sum below the spend is about fewer days
    page.notes(t.DAYS_NOTE, *([t.ADS_NOTE.format(period=ad_days)] if ad_days else []))
    return page


def _operators_sheet(book: Workbook, report: PeriodReport) -> None:
    page, table = SheetWriter(book, t.SHEET_OPERATORS), report.operators
    if table.total is None:
        page.text(t.NOTHING_DONE if report.has_work else t.NO_WORK)
        return
    names = [label(report.heading.names.operators, row.operator_id, t.UNKNOWN_OPERATOR) for row in table.rows]
    columns = [
        Column(t.OPERATOR, name_width([t.OPERATOR, *names]), TEXT),
        Column(t.HANDLED, 10),
        *STATUS_COLUMNS,
        Column(t.COMMENTS, 10),
        Column(t.FIRST_ANSWERS, 14),
        *(
            Column(measure, 13, DURATION, group=t.RESPONSE_GROUP.format(time=time))
            for time in (t.WORKING_TIME, t.CALENDAR_TIME)
            for measure in (t.AVERAGE, t.MEDIAN, t.P90)
        ),
    ]
    page.header(columns)
    page.set_widths(columns)
    for name, row in zip(names, table.rows, strict=True):
        page.line(columns, [name, *_work(row.work)])
    page.line(columns, [t.TOTAL, *_work(table.total)], Emphasis.TOTAL)
    page.freeze_titles()
    page.add_filter(columns, len(table.rows))
    page.notes(*t.OPERATORS_NOTES)


def _work(work: Work) -> list[Value]:
    return [
        work.handled,
        *_statuses(work.statuses),
        work.comments,
        work.response.leads,
        *_durations(work.response.working),
        *_durations(work.response.calendar),
    ]


def _courses_sheet(book: Workbook, report: PeriodReport) -> SheetWriter:
    names = [label(report.heading.names.courses, row.key, t.UNKNOWN_COURSE) for row in report.courses]
    columns = [Column(t.COURSE, name_width([t.COURSE, *names]), TEXT)]
    return _groups_sheet(book, report, t.SHEET_COURSES, columns, report.courses, [[name] for name in names])


def _districts_sheet(book: Workbook, report: PeriodReport) -> None:
    districts = report.heading.names.districts
    names = [label(districts, row.key, t.UNKNOWN_DISTRICT) for row in report.districts]
    regions = [districts[row.key].region if row.key in districts else t.DASH for row in report.districts]
    columns = [
        Column(t.DISTRICT, name_width([t.DISTRICT, *names]), TEXT),
        Column(t.REGION, name_width([t.REGION, *regions]), TEXT),
    ]
    titles = [[name, region] for name, region in zip(names, regions, strict=True)]
    _groups_sheet(book, report, t.SHEET_DISTRICTS, columns, report.districts, titles)


def _groups_sheet(
    book: Workbook,
    report: PeriodReport,
    title: str,
    name_columns: Sequence[Column],
    rows: Sequence[GroupRow],
    names: Sequence[Sequence[str]],
) -> SheetWriter:
    """Leads by course or by district; `names` are the first cells of the rows."""
    page, now, before = SheetWriter(book, title), report.current, report.previous
    if now.counts is None:
        page.text(t.NOTHING_ARRIVED)
        return page
    everybody = not report.heading.filters.operator_ids
    columns = [
        *name_columns,
        Column(t.LEADS, 9),
        Column(t.BEFORE, 10),
        Column(t.CHANGE, 11, GROWTH),
        Column(t.PERSONS, 10),
        Column(t.PROCESSED, 10),
        Column(t.PROCESSED_SHARE, 11, SHARE),
        *STATUS_COLUMNS,
    ]

    def values(counts: LeadCounts, earlier: int | None) -> list[Value]:
        return [
            counts.leads,
            earlier,
            _growth(report, counts.leads, earlier),
            counts.persons,
            counts.processed,
            counts.processed_share if everybody else None,
            *_statuses(counts.statuses),
        ]

    page.header(columns)
    page.set_widths(columns)
    for name, row in zip(names, rows, strict=True):
        page.line(columns, [*name, *values(row.counts, row.before)])
    total = values(now.counts, before.counts.leads if before.counts else None)
    page.line(columns, [t.TOTAL, *[""] * (len(name_columns) - 1), *total], Emphasis.TOTAL)
    page.freeze_titles()
    page.add_filter(columns, len(rows))
    page.notes(t.PERSONS_NOTE)
    return page


def _funnel_sheet(book: Workbook, report: PeriodReport) -> None:
    """The funnel of all leads; below it the same stages for every course and source."""
    page, names = SheetWriter(book, t.SHEET_FUNNEL), report.heading.names
    if report.funnel is None:
        page.text(t.NOTHING_ARRIVED)
        return
    stages = list(t.STAGES.values())
    by_course = [
        (label(names.courses, group.key, t.UNKNOWN_COURSE), group.stages)
        for group in _unknown_last(report.course_funnels)
    ]
    by_source = [(label(names.sources, group.key, t.DASH), group.stages) for group in report.source_funnels]
    width = name_width([*stages, *(name for name, _stages in [*by_course, *by_source])])
    columns = [
        Column(t.STAGE, width, TEXT),
        Column(t.REACHED, 12),
        Column(t.BEFORE, 12),
        Column(t.CHANGE, 12, GROWTH),
        Column(t.DIRECT, 12),
        Column(t.STEP_SHARE, 13, SHARE),
        Column(t.TOTAL_SHARE, 13, SHARE),
    ]
    page.header(columns)
    before = report.funnel_before or [None] * len(report.funnel)
    for stage, earlier in zip(report.funnel, before, strict=True):
        reached = earlier.count if earlier else None
        values = [
            t.STAGES[stage.stage],
            stage.count,
            reached,
            _growth(report, stage.count, reached),
            stage.direct,
            stage.step_share,
            stage.total_share,
        ]
        page.line(columns, values)
    chart = ranking_chart(
        t.CHART_FUNNEL, page.sheet, range(page.body, page.body + len(report.funnel)), t.REACHED
    )
    chart.width, chart.height = 9, 6.2  # as wide as the four columns under it, high enough for long names
    page.sheet.add_chart(chart, "I1")
    page.notes(*t.FUNNEL_NOTES)

    page.row += 1
    columns = [
        Column(t.COURSE_OR_SOURCE, width, TEXT),
        *(Column(stage, 12, group=t.REACHED) for stage in stages),
        *(Column(stage, 12, SHARE, group=t.TOTAL_SHARE) for stage in stages[1:]),
    ]
    page.header(columns)
    page.set_widths(columns)
    page.repeat_titles()  # those of this table: the one above never gets to a second page
    for section, groups in ((t.SHEET_COURSES, by_course), (t.SOURCES, by_source)):
        page.section(columns, section)
        for name, reached_stages in groups:
            counts = [stage.count for stage in reached_stages]
            shares = [stage.total_share for stage in reached_stages[1:]]
            page.line(columns, [name, *counts, *shares])
    page.sheet.freeze_panes = "B1"


def _coverage_sheet(book: Workbook, report: PeriodReport) -> None:
    page, names, total = SheetWriter(book, t.SHEET_COVERAGE), report.heading.names, report.current.coverage
    if total is None:
        page.text(t.NOTHING_ARRIVED)
        return
    sections = {
        t.SHEET_COURSES: [
            (label(names.courses, group.key, t.UNKNOWN_COURSE), group.coverage)
            for group in _unknown_last(report.course_coverage)
        ],
        t.SHEET_DISTRICTS: [
            (label(names.districts, group.key, t.UNKNOWN_DISTRICT), group.coverage)
            for group in _unknown_last(report.district_coverage)
        ],
    }
    shown = [name for rows in sections.values() for name, _ in rows]
    columns = [
        Column(t.COURSE_OR_DISTRICT, name_width([t.COURSE_OR_DISTRICT, *shown]), TEXT),
        Column(t.LEADS, 12),
        Column(t.IN_VOUCHER, 17),
        Column(t.COVERAGE, 14, SHARE),
        Column(t.TO_CHECK, 23),
        Column(t.SEVERAL, 23),
    ]
    page.header(columns)
    page.set_widths(columns)
    page.line(columns, [t.TOTAL, *_coverage(total)], Emphasis.TOTAL)
    for section, rows in sections.items():
        page.section(columns, section)
        for name, coverage in rows:
            page.line(columns, [name, *_coverage(coverage)])
    page.freeze_titles()
    if total.found is None:
        page.notes(t.NO_VOUCHER_LIST)


# ------------------------------------------------------------------------------------------- parts of a line
def _statuses(counts: StatusCounts | None) -> list[int | None]:
    """In the order of `STATUS_COLUMNS`."""
    return [getattr(counts, status or "no_status") if counts else None for status in t.STATUS_NAMES]


def _coverage(coverage: Coverage) -> list[Value]:
    return [
        coverage.leads,
        coverage.found,
        coverage.found_share,
        coverage.to_check,
        coverage.several,
    ]


def _durations(durations: Durations) -> list[Value]:
    return [_days(seconds) for seconds in (durations.average, durations.median, durations.p90)]


def _days(seconds: float | None) -> float | None:
    return None if seconds is None else seconds / SECONDS_PER_DAY


def _spend_title(currency: str) -> str:
    return t.SPEND_IN.format(currency=currency_sign(currency)) if currency else t.SPEND


def _spend_width(total: Decimal, currency: str) -> float:
    """Wide enough for the total, the longest amount: in a narrower column Excel shows ### instead of it."""
    return max(11, len(money(total, currency)) + 3)


def _unknown_last(groups: Iterable[Keyed]) -> list[Keyed]:
    return sorted(groups, key=lambda group: group.key is None)
