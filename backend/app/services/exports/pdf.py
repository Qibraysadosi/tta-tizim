"""The daily summary: one page for the screen of a phone, made to be sent on in a messenger (TZ 4.8, 4.10).

The page is as wide as a phone and as high as its content. So it opens in a readable size without zooming and
never breaks into two pages, however many operators there are.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from functools import cache
from io import BytesIO
from pathlib import Path
from typing import Any, BinaryIO, Literal

from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from app.models.enums import LeadStatus
from app.services.exports import look
from app.services.exports import texts as t
from app.services.exports.formats import duration, moment, money, number, percent, period, weekday
from app.services.exports.report_data import DailySummary, label
from app.services.metrics.ads import NoSpend
from app.services.metrics.exam import ExamMark
from app.services.metrics.filters import change
from app.services.metrics.operators import Work

WIDTH = 400.0  # points; the screens of phones are 360 to 430 of their own units wide
MARGIN = 20.0
RIGHT = WIDTH - MARGIN
INNER = RIGHT - MARGIN
ROW = 23.0  # a line of a table
NEXT_LINE = 15.0  # how much lower a long text goes on
MAX_LINES = 3  # then it is cut
NAME_WIDTH, HANDLED_AT, KELADI_AT = 150.0, 212.0, 262.0  # the table of the operators
BODY, LABEL = 12.0, 11.0  # sizes of the text; a narrow phone shrinks the page, so nothing is smaller
VALUES = (24.0, 20.0, 16.0)  # sizes for the number of a tile

FONTS = Path(__file__).parent / "fonts"
REGULAR, BOLD = "GolosText-Regular", "GolosText-SemiBold"
CAP_HEIGHT = 0.7  # of the size


def write_daily_summary(summary: DailySummary, stream: BinaryIO) -> None:
    """Drawn twice: on a scratch page to find out the height, then on the real one."""
    _register_fonts()
    height = -_draw(Canvas(BytesIO()), summary, 0.0)
    filters = summary.heading.filters
    canvas = Canvas(stream, pagesize=(WIDTH, height), lang="uz")
    canvas.setTitle(f"{t.DAILY}, {period(filters.first, filters.last)}")
    canvas.setAuthor(summary.heading.organization)
    canvas.setSubject(t.DAILY)
    canvas.setCreator(t.PANEL)
    _draw(canvas, summary, height)
    canvas.save()


def _draw(canvas: Canvas, summary: DailySummary, top: float) -> float:
    """Everything from `top` downwards; returns where it ends."""
    pen = _Pen(canvas, top)
    _header(pen, summary)
    _leads(pen, summary)
    _statuses(pen, summary)
    _tiles(pen, summary)
    _courses(pen, summary)
    _operators(pen, summary)
    pen.skip(18)
    pen.text(t.MADE_BY_PANEL.format(moment=moment(summary.heading.created_at)), color=look.INK_3)
    pen.skip(BODY + MARGIN)
    return pen.y


# ------------------------------------------------------------------------------------------------ the pen
class _Pen:
    """Draws from top to bottom; `y` is where the next thing begins."""

    def __init__(self, canvas: Canvas, top: float) -> None:
        self.canvas, self.y = canvas, top

    def skip(self, height: float) -> None:
        self.y -= height

    def text(
        self,
        text: str,
        x: float = MARGIN,
        *,
        size: float = BODY,
        bold: bool = False,
        color: str = look.INK,
        align: Literal["left", "right"] = "left",
        width: float = INNER,
        below: float = 0,
    ) -> None:
        """One line whose capitals begin `below` points under `y`; cut when it is longer than `width`."""
        font = BOLD if bold else REGULAR
        self.canvas.setFont(font, size)
        self.canvas.setFillColor(HexColor(f"#{color}"))
        baseline = self.y - below - CAP_HEIGHT * size
        draw = self.canvas.drawRightString if align == "right" else self.canvas.drawString
        draw(x, baseline, _fitted(text, font, size, width))

    def row_text(self, text: str, x: float = MARGIN, *, size: float = BODY, **options: Any) -> None:
        """The same in the middle of a row that begins at `y`."""
        self.text(text, x, size=size, below=(ROW - CAP_HEIGHT * size) / 2, **options)

    def name(self, name: str, width: float, *, bold: bool = False) -> None:
        """The first cell of a row, and the end of the row: a long name makes it higher."""
        for line in _in_lines(name, width):
            self.row_text(line, width=width, bold=bold)
            self.skip(NEXT_LINE)
        self.skip(ROW - NEXT_LINE)

    def box(
        self, x: float, width: float, height: float, color: str, *, below: float = 0, radius: float = 0
    ) -> None:
        self.canvas.setFillColor(HexColor(f"#{color}"))
        bottom = self.y - below - height
        if radius:
            self.canvas.roundRect(x, bottom, width, height, min(radius, width / 2), stroke=0, fill=1)
        else:
            self.canvas.rect(x, bottom, width, height, stroke=0, fill=1)

    def strip(self, text: str, *, color: str, background: str) -> None:
        """A line that must not be overlooked, from edge to edge."""
        self.box(0, WIDTH, 30, background)
        self.text(text, bold=True, color=color, below=11)
        self.skip(30)

    def rule(self, x: float = MARGIN, width: float = INNER) -> None:
        self.box(x, width, 0.75, look.RULE)


@cache
def _register_fonts() -> None:
    for name in (REGULAR, BOLD):
        pdfmetrics.registerFont(TTFont(name, str(FONTS / f"{name}.ttf")))


def _printable(text: str) -> str:
    """Without the characters the font does not have: a display name from Telegram may bring emoji along.

    It also lacks U+02BB, which Uzbek keyboards write in o' and g'; the quotation mark U+2018 looks the same.
    """
    font, text = pdfmetrics.getFont(REGULAR), text.replace("\u02bb", "\u2018")
    assert isinstance(font, TTFont)
    return "".join(char for char in text if ord(char) in font.face.charToGlyph).strip() or t.DASH


def _fitted(text: str, font: str, size: float, width: float) -> str:
    """The text, or as much of its beginning as fits, with an ellipsis."""
    text = _printable(text)
    if pdfmetrics.stringWidth(text, font, size) <= width:
        return text
    while text and pdfmetrics.stringWidth(f"{text}…", font, size) > width:
        text = text[:-1]
    return f"{text.rstrip()}…"


def _in_lines(text: str, width: float, size: float = BODY) -> list[str]:
    """A long text goes on in the next lines; what does not fit even into the last one is cut by `_Pen.text`.

    Only ordinary spaces divide it: a number stays together with its unit.
    """
    lines = [""]
    for word in _printable(text).split(" "):
        longer = f"{lines[-1]} {word}" if lines[-1] else word
        is_full = pdfmetrics.stringWidth(longer, REGULAR, size) > width
        if lines[-1] and is_full and len(lines) < MAX_LINES:
            lines.append(word)
        else:
            lines[-1] = longer
    return lines


def _value_size(text: str, width: float) -> float:
    """The largest size in which all of it fits: an amount in so'm is long and must not lose its unit."""
    fitting = (size for size in VALUES if pdfmetrics.stringWidth(text, BOLD, size) <= width)
    return next(fitting, VALUES[-1])


# ----------------------------------------------------------------------------------------- parts of the page
def _header(pen: _Pen, summary: DailySummary) -> None:
    heading, today = summary.heading, summary.heading.filters.first
    organization = _in_lines(heading.organization, INNER)
    pen.box(0, WIDTH, 103 + NEXT_LINE * len(organization), look.ACCENT)
    pen.skip(20)
    for line in organization:
        pen.text(line, color=look.ACCENT_SOFT)
        pen.skip(NEXT_LINE)
    pen.skip(8)
    pen.text(period(today, today), size=26, bold=True, color=look.ON_ACCENT)
    pen.skip(32)
    pen.text(f"{t.DAILY}, {weekday(today)}", color=look.ON_ACCENT)
    pen.skip(19)
    pen.text(t.AS_OF.format(moment=moment(heading.as_of)), color=look.ACCENT_SOFT)
    pen.skip(24)
    if summary.today.counts is None:
        pen.strip(t.DAY_IS_EMPTY, color=look.WARN, background=look.WARN_SOFT)
    elif not heading.is_complete:
        pen.strip(t.DAY_IS_NOT_OVER, color=look.INK, background=look.ACCENT_SOFT)


def _leads(pen: _Pen, summary: DailySummary) -> None:
    """The number of the day, as large as the page allows."""
    counts, before = summary.today.counts, summary.yesterday.counts
    leads, leads_before = counts.leads if counts else None, before.leads if before else None
    pen.skip(20)
    pen.text(t.LEADS, color=look.INK_2)
    pen.text(t.DAY_BEFORE.format(value=number(leads_before)), RIGHT, color=look.INK_2, align="right")
    pen.skip(20)
    pen.text(number(leads), size=54, bold=True)
    # Half a day against a whole one would look like a collapse.
    growth = change(leads, leads_before) if summary.heading.is_complete else None
    if growth is not None:
        arrow = "↑ " if growth > 0 else "↓ " if growth < 0 else ""
        pen.text(f"{arrow}{percent(abs(growth))}", RIGHT, size=20, bold=True, align="right")
    if counts:
        persons = t.PERSONS_COUNT.format(count=number(counts.persons))
        pen.text(persons, RIGHT, color=look.INK_2, align="right", below=30)
    pen.skip(56)


def _statuses(pen: _Pen, summary: DailySummary) -> None:
    """The leads of the day as one bar, and the numbers of its parts."""
    statuses = summary.today.counts.statuses if summary.today.counts else None
    values: dict[LeadStatus | None, int | None] = {
        status: getattr(statuses, status or "no_status") if statuses else None for status in t.STATUS_NAMES
    }
    height, gap = 16.0, 1.5
    if drawn := {status: value for status, value in values.items() if value}:
        width, x = INNER - gap * (len(drawn) - 1), MARGIN
        for status, value in drawn.items():
            part = width * value / sum(drawn.values())
            pen.box(x, part, height, look.STATUS_MARKS[status], radius=2)
            x += part + gap
    else:
        pen.box(MARGIN, INNER, height, look.RULE, radius=2)
    pen.skip(height + 6)
    column = (INNER - 24) / 2
    names = list(t.STATUS_NAMES.items())
    for left, right in zip(names[:3], names[3:], strict=True):
        for x, (status, name) in ((MARGIN, left), (MARGIN + column + 24, right)):
            pen.box(x, 9, 9, look.STATUS_MARKS[status], below=7, radius=2)
            pen.row_text(name, x + 16)
            pen.row_text(number(values[status]), x + column, bold=True, align="right")
        pen.skip(ROW)
    pen.skip(12)


@dataclass(frozen=True, slots=True)
class _Tile:
    title: str
    value: str
    notes: Sequence[str]
    color: str = look.INK


def _tiles(pen: _Pen, summary: DailySummary) -> None:
    """Two in a row, divided by hairlines."""
    tiles = [
        _processed_tile(summary),
        _neglected_tile(summary),
        _coverage_tile(summary),
        _cost_tile(summary),
        *_student_tiles(summary),
    ]
    half = WIDTH / 2
    for left, right in zip(tiles[::2], tiles[1::2], strict=True):
        pen.rule(0, WIDTH)
        lines = max(_tile(pen, left, MARGIN), _tile(pen, right, half + 16))
        height = 70 + NEXT_LINE * lines
        pen.box(half, 0.75, height, look.RULE)
        pen.skip(height)
    pen.rule(0, WIDTH)


def _tile(pen: _Pen, tile: _Tile, x: float) -> int:
    """Returns how many lines its notes take."""
    width = WIDTH / 2 - 16 - MARGIN
    size = _value_size(tile.value, width)
    baseline = 32 + CAP_HEIGHT * VALUES[0]  # one for both tiles of a row, whatever the size of the number
    pen.text(tile.title, x, size=LABEL, color=look.INK_2, width=width, below=15)
    pen.text(
        tile.value, x, size=size, bold=True, color=tile.color, width=width, below=baseline - CAP_HEIGHT * size
    )
    lines = [line for note in tile.notes for line in _in_lines(note, width, LABEL)]
    for position, line in enumerate(lines):
        pen.text(line, x, size=LABEL, color=look.INK_3, width=width, below=61 + NEXT_LINE * position)
    return len(lines)


def _processed_tile(summary: DailySummary) -> _Tile:
    counts = summary.today.counts
    if not summary.has_work:
        return _Tile(t.PROCESSED_SHARE, t.DASH, [t.NO_GROUP_HISTORY])
    notes = [t.COUNT_OF_LEADS.format(count=number(counts.processed))] if counts else []
    notes.append(t.DAY_BEFORE.format(value=percent(summary.yesterday.processed_share)))
    return _Tile(t.PROCESSED_SHARE, percent(summary.today.processed_share), notes)


def _neglected_tile(summary: DailySummary) -> _Tile:
    today, month = summary.today.neglected, summary.month_neglected
    count = today.count if today else None
    since = t.NEGLECTED_SINCE.format(hours=number(summary.neglect_hours, 1))
    notes = [since if summary.has_work else t.NO_GROUP_HISTORY]
    if summary.has_work or month:
        notes.append(t.IN_30_DAYS.format(value=number(month.count if month else None)))
    if month and month.unknown:
        notes.append(t.NOT_KNOWN.format(count=number(month.unknown)))
    return _Tile(t.NEGLECTED, number(count), notes, look.DANGER if count else look.INK)


def _coverage_tile(summary: DailySummary) -> _Tile:
    today, month = summary.today.coverage, summary.month_coverage
    if today and today.found is None:
        return _Tile(t.COVERAGE, t.DASH, [t.NO_VOUCHERS])
    notes = [t.COUNT_OF_LEADS.format(count=number(today.found))] if today else []
    if today and today.to_check:
        notes.append(t.CHECK_SOME.format(count=number(today.to_check)))
    if today and today.several:
        notes.append(t.SEVERAL_FIT.format(count=number(today.several)))
    notes.append(t.IN_30_DAYS.format(value=percent(month.found_share if month else None)))
    return _Tile(t.COVERAGE, percent(today.found_share if today else None), notes)


def _cost_tile(summary: DailySummary) -> _Tile:
    """Usually there is one currency; the costs in another one stand below."""
    costs, reason = summary.today.ads.costs, summary.today.ads.reason
    if not costs:
        is_later = reason == NoSpend.LEADS_NOT_LOADED
        return _Tile(t.PER_LEAD, t.DASH, [t.NO_LEADS_THAT_DAY if is_later else t.NO_SPEND_THAT_DAY])
    notes = [t.SPENT.format(amount=money(costs[0].spend, costs[0].currency))]
    notes += [
        f"{money(c.per_lead, c.currency)}, {t.SPENT.format(amount=money(c.spend, c.currency))}"
        for c in costs[1:]
    ]
    return _Tile(t.PER_LEAD, money(costs[0].per_lead, costs[0].currency), notes)


def _student_tiles(summary: DailySummary) -> Iterator[_Tile]:
    exam = summary.exam
    if exam is None:
        yield _Tile(t.NOT_ADMITTED, t.DASH, [t.NO_ATTENDANCE])
        yield _Tile(t.AT_RISK, t.DASH, [t.NO_ATTENDANCE])
        return
    refused, marks = len(exam.not_admitted), [student.mark for student in exam.at_risk]
    risks = [
        t.RISK_IMPOSSIBLE.format(count=marks.count(ExamMark.IMPOSSIBLE)),
        t.RISK_PACE.format(count=marks.count(ExamMark.PACE)),
    ]
    yield _Tile(t.NOT_ADMITTED, number(refused), t.FINISHED_GROUPS, look.DANGER if refused else look.INK)
    yield _Tile(t.AT_RISK, number(len(marks)), risks, look.WARN if marks else look.INK)


def _section(pen: _Pen, title: str) -> None:
    pen.skip(24)
    pen.text(title, size=15, bold=True, color=look.ACCENT)
    pen.skip(20)


def _courses(pen: _Pen, summary: DailySummary) -> None:
    """What the leads of the day were for, the most wanted course on top."""
    if not summary.courses:
        return
    _section(pen, t.CHART_COURSES)
    most, longest = max(group.counts.leads for group in summary.courses), 120.0
    for group in sorted(summary.courses, key=lambda group: group.key is None):
        name = label(summary.heading.names.courses, group.key, t.UNKNOWN_COURSE)
        leads = group.counts.leads
        pen.box(RIGHT - 32 - longest, longest * leads / most, 9, look.SERIES, below=7, radius=2)
        pen.row_text(number(leads), RIGHT, bold=True, align="right")
        pen.name(name, RIGHT - 32 - longest - 12 - MARGIN)


def _operators(pen: _Pen, summary: DailySummary) -> None:
    _section(pen, t.OPERATORS_OF_THE_DAY)
    table = summary.operators
    if table.total is None:
        for line in _in_lines(t.NOBODY_WORKED if summary.has_work else t.NO_WORK, INNER):
            pen.row_text(line, color=look.INK_3)
            pen.skip(NEXT_LINE)
        pen.skip(ROW - NEXT_LINE)
        return
    titles = (
        (t.HANDLED_SHORT, HANDLED_AT),
        (t.STATUS_NAMES[LeadStatus.KELADI], KELADI_AT),
        (t.RESPONSE_SHORT, RIGHT),
    )
    for title, x in titles:
        pen.row_text(title, x, size=LABEL, color=look.INK_3, align="right")
    pen.skip(ROW)
    pen.rule()
    for row in table.rows:
        _operator(pen, label(summary.heading.names.operators, row.operator_id, t.UNKNOWN_OPERATOR), row.work)
    pen.box(0, WIDTH, ROW, look.ACCENT_SOFT)
    _operator(pen, t.TOTAL, table.total, is_total=True)
    pen.skip(12)
    for note in t.OPERATORS_OF_THE_DAY_NOTES:
        for line in _in_lines(note, INNER):
            pen.text(line, color=look.INK_3)
            pen.skip(NEXT_LINE)
        pen.skip(4)


def _operator(pen: _Pen, name: str, work: Work, *, is_total: bool = False) -> None:
    pen.row_text(number(work.handled), HANDLED_AT, bold=True, align="right")
    pen.row_text(number(work.statuses.keladi), KELADI_AT, bold=is_total, align="right")
    answered = duration(work.response.working.median)
    pen.row_text(answered, RIGHT, bold=is_total, align="right", width=RIGHT - KELADI_AT - 6)
    pen.name(name, NAME_WIDTH, bold=is_total)
    pen.rule()
