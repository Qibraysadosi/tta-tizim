"""Groups and attendance, exported by hand from the state voucher system (TZ 2.4, 4.9).

The real file is not known, so two shapes are read: a row per student with a column per day, and a row per
student and day. The groups themselves may stand on a sheet of their own.

A full file replaces what is stored for its groups and months. Hours that outlive the correction of a wrong
day would keep a total too high, and a student would be let in to the exam by mistake.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from functools import cache, lru_cache
from itertools import pairwise
from typing import Any, TypeGuard

from sqlalchemy import Executable, delete, func, insert, select, update

from app.core.chunks import chunked
from app.core.clock import local_today
from app.models import Attendance, VoucherCitizen, VoucherGroup
from app.models.enums import CitizenOrigin, ImportKind, VoucherStatus
from app.services.importers.base import CONFIRMED, ImportContext, ImportFailed, ImportQuestion
from app.services.importers.mapping import (
    FieldSpec,
    MappedTable,
    TabularImporter,
    group_key,
    open_mapped,
    value_key,
)
from app.services.importers.snapshot import (
    FULL_SNAPSHOT,
    MAX_LOSS,
    SMALL_LOSS,
    History,
    added_by,
    close_wrong_groups,
    history,
    take_note,
)
from app.services.importers.tabular import (
    SHEET_NAME,
    Cell,
    Header,
    Record,
    Table,
    as_text,
    parse_date,
    parse_number,
    sheet_label,
)
from app.services.normalize import ParsedName, name_similarity, normalize_text, parse_name
from app.services.normalize.names import ONE_SLIP

# Question of the column wizard: how many hours is a mark such as "+" worth?
LESSON_HOURS = "lesson_hours"

MAX_HOURS = 12  # of one day; arrival and departure times would add up to more
MAX_GROUP_HOURS = 9999  # as much as the column holds
# Of a lesson. A year such as 1026 is a typing error, and its hours would count for the whole group.
MAX_AGE = timedelta(days=5 * 365)

# "K" is missing on purpose: in school journals it means "kasal" (ill), not "keldi".
_PRESENT = {"+", "keldi", "kelgan", "bor", "ha", "da", "v", "✓", "✔", "√", "true"}
_ABSENT = {"-", "–", "—", "−", "y", "yoq", "n", "nb", "n b", "kelmadi", "kelmagan", "net", "false"}
_CLOCK = re.compile(r"(\d{1,2}):([0-5]\d)")
# "Karimova D.A.": two sisters of one group would become one student with twice the hours.
_INITIAL = re.compile(r"(?<!\w)(?:[^\W\d_](?=[.\s]|$)|(?:Sh|Ch|Yu|Ya|Yo)\.)", re.IGNORECASE)
# Stands in place of a name in a line of totals. As a student it would multiply the hours of the group.
_TOTAL = re.compile(r"\b(jami|umumiy|itogo|vsego|total|soni|ortacha|foiz\w*|kel(ma)?ganlar)\b")

_COPY = re.compile(r"(?i)\b(nusxa\w*|нусха\w*|копия|copy|of)\b")

_STUDENT = r"(oquvchi|tinglovchi|talaba|fuqaro|slushatel|student)"
# Their names may stand in every row, too: "O'qituvchi F.I.Sh." before "O'quvchi F.I.Sh."
_STAFF = r"(oqituvchi|ustoz|masul|rahbar|prepodavatel|pedagog|teacher|kurator)"

_GROUP_DATES = ("starts_on", "ends_on")
_GROUP_HOURS = ("planned_hours", "held_hours")


# "Guruh: MAS-01", "Группа № 5", "MAS-01 guruhi", "1-guruh": a title above the table of one group.
_GROUP = r"(?:guruh|гуру[ҳх]|групп|group)\w*"
GROUP_IN_TITLE = (
    rf"(?i){_GROUP}[^:,;\d]*:\s*([^,;]+)|{_GROUP}\s*(?:raqami|рақами|nomi|номи)?\s*№?\s*(\S*\d\S*)"
    rf"|(\S*\d\S*?)[\s-]*{_GROUP}"
)


class AttendanceImporter(TabularImporter):
    kind = ImportKind.ATTENDANCE
    fields = (
        FieldSpec(
            "group",
            (r"guruh.*(raqam|kod|nom)|(nomer|kod|nazvani\w*) grup", r"^guruh|^grup|^group"),
            required=True,
            in_title=GROUP_IN_TITLE,
        ),
        FieldSpec(
            "name",
            (
                rf"{_STUDENT}.*\bf ?i ?(sh|o)\b|\bf ?i ?(sh|o)\b.*{_STUDENT}",
                rf"^(?!.*{_STAFF}).*(\bf ?i ?(sh|o)\b|familiya.*\b(ism|imya)|\bism.*familiya|\bfull name)",
                r"^(oquvchi|tinglovchi|talaba|slushatel|student)$",
                r"^(ismi?|imya|(first )?name)$",
            ),
        ),
        FieldSpec("last_name", (r"^familiya(si)?$|^(last name|surname)$",)),
        FieldSpec("middle_name", (r"\botasi(ning)? ism|otchestv|^middle name$", r"^sharifi?$")),
        FieldSpec(
            "application_no", (r"\bariza\w* (malumot\w* )?(raqam|nomer|kod)|\b(nomer|raqam) (ariza|zayav)",)
        ),
        FieldSpec(
            "day",
            (
                r"^(dars|mashgulot|davomat)\w* (sana|kun)|^data (zanyat|urok|posesh)",
                r"^(sana(si)?|kuni?|data|date|day)$",
            ),
            kind="date",
        ),
        FieldSpec(
            "hours",
            (
                r"(qatnash|davomat|kelgan|posesh|attend)\w* (.* )?(soat|chas|hour)",
                r"^(dars )?soat(i|lar|lari)?( soni)?$|^(kol vo |kolichestvo )?chas(i|ov)$|^hours$",
                r"^(davomat|qatnash\w*|posesha\w*|attendance|keldi)$",
            ),
        ),
        FieldSpec("direction", (r"yonalish|napravlen", r"mutaxassislik|\bkasb|profess", r"\bkurs|\bcourse")),
        FieldSpec("starts_on", (r"boshlan", r"\bnachal|\bstart"), kind="date"),
        FieldSpec("ends_on", (r"\btuga|yakun", r"okonchan|zaversh|\bend\b"), kind="date"),
        FieldSpec("planned_hours", (r"reja.*soat|soat.*reja|plan.*chas|chas.*plan|planned",), kind="number"),
        FieldSpec(
            "held_hours",
            (r"\bot(il)?gan (.* )?soat|(provede|proyde|otrabot)\w* (.* )?chas|\bheld",),
            kind="number",
        ),
    )
    marker = (
        r"davomat|posesha|attendance",
        r"\bsoat|\bchas(i|ov)\b|\bhours\b",
        # A day above a column. Small numbers are left out: sheets of any file may be called 1, 2, 3.
        r"^(1[3-9]|2\d|3[01]|\d{1,2} \d{1,2}( \d{4})?|\d{4} \d{1,2} \d{1,2})$",
        r"^guruhlar$|^gruppi$|^groups$",
    )
    options = {FULL_SNAPSHOT: True, LESSON_HOURS: 4}

    def run(self, ctx: ImportContext) -> None:
        reader = _Reader(ctx)
        with open_mapped(ctx, self.fields) as source:
            for table in source.tables:
                reader.read(table)
        if not (reader.sheets or ctx.report.failed):
            raise ImportFailed("days_missing")
        reader.finish()
        _Writer(ctx, reader).write()
        ctx.report.summary |= {
            "sheets": reader.sheets,
            "skipped_sheets": [*source.unreadable, *reader.skipped],
            "groups": len(reader.groups.used),
            "new_groups": len(reader.groups.opened),
            "unknown_courses": reader.groups.unknown_courses,
        }


# --- Hours ------------------------------------------------------------------------------------------------

Hours = Decimal | None  # None: something is written there, but nobody can say how many hours it means


@lru_cache(maxsize=10_000)
def _hours(cell: Cell, lesson: Decimal) -> Hours:
    """Hours of one cell: a number, a time such as "3:30", or a mark for present or absent."""
    mark = value_key(cell)
    if mark in _PRESENT:
        number: Decimal | None = lesson
    elif mark in _ABSENT:
        number = Decimal(0)
    elif clock := _CLOCK.fullmatch(as_text(cell)):
        number = int(clock[1]) + Decimal(int(clock[2])) / 60
    else:
        number = parse_number(cell)
    return round(number, 2) if number is not None and 0 <= number <= MAX_HOURS else None


def _together(first: Hours, second: Hours) -> Hours:
    """Two lessons of one day. Their sum is as doubtful as any of them, and a day has only 24 hours."""
    if first is None or second is None or first + second > MAX_HOURS:
        return None
    return first + second


# --- Days above the columns -------------------------------------------------------------------------------

_WORDS = re.compile(r"\d+|[^\W\d_]+")
_WHOLE_DATE = re.compile(r"\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}[./-]\d{1,2}[./-]\d{1,2}")
_NUMERIC_MONTH = re.compile(r"(?<![\d./-])(?:(\d{1,2})[./](20\d\d)|(20\d\d)[./-](\d{1,2}))(?![./-]?\d)")

Month = tuple[int | None, int]  # the year may be unknown


def _stated_month(text: str) -> Month | None:
    """The month that "12.2026", "2026-yil dekabr" or "Dekabr" is about. A whole date is about a day, but two
    of them are a period, and "01.12.2026 – 31.12.2026" is a month."""
    dates = {day for found in _WHOLE_DATE.findall(text) if (day := parse_date(found))}
    if len(dates) > 1 and len(period := _months_of(dates)) == 1:
        return next(iter(period))
    if match := _NUMERIC_MONTH.search(text):
        return int(match[2] or match[3]), int(match[1] or match[4])
    words = _WORDS.findall(text)
    months = {
        named.month
        for before, word in pairwise(["", *words])
        if not (before.isdecimal() and len(before) < 3) and (named := parse_date(f"1 {word} 2000"))
    }
    years = {int(word) for word in words if re.fullmatch(r"20\d\d", word)}
    return (years.pop() if len(years) == 1 else None, months.pop()) if len(months) == 1 else None


def _sheet_month(table: Table) -> Month | None:
    """The month named by the sheet and the titles above the table, unless they contradict each other."""
    # "MAS-01 noyabr" is not about the first of November: the group goes before the month is looked for.
    label = table.stated.get(SHEET_NAME)
    name = table.name.replace(label, " ") if label else table.name
    stated = [month for text in (name, *table.titles) if (month := _stated_month(text))]
    years, months = {year for year, _ in stated if year}, {month for _, month in stated}
    if len(months) != 1 or len(years) > 1:
        return None
    return years.pop() if years else None, months.pop()


def day_columns(table: Table, today: date) -> list[tuple[Header, date | None]]:
    """Every column that stands for a day; the day is None when it is not clear which one."""
    month = _sheet_month(table)
    return [(header, _day_of(header, table, month, today)) for header in table.headers if header.is_day]


def _has_gap(table: Table) -> bool:
    """Is there a column without a heading before the last day? It may be a hidden day, which is not read."""
    named = {place for row in table.header_rows for place, cell in enumerate(row) if cell is not None}
    last_day = max(header.index for header in table.headers if header.is_day)
    return any(place not in named for place in range(min(named), last_day))


def _day_of(header: Header, table: Table, month: Month | None, today: date) -> date | None:
    """A date written in full, or a day number whose month stands in the line above it or in the title."""
    line = table.header_rows[0][: header.index + 1]
    above = next((cell for cell in reversed(line) if cell is not None), None)  # the day itself, if one line
    without_weekday = re.sub(r"^\D+", "", header.title)  # "Se 01.12.2026"
    if day := parse_date(above) or parse_date(header.value) or parse_date(without_weekday):
        return day
    if isinstance(header.value, float) and not header.value.is_integer():
        return None  # 1.1 was perhaps typed as 1.10
    numbers = [int(number) for number in re.findall(r"\d+", header.title)]
    if named := parse_date(f"{header.title} 2000"):  # "1-dekabr (seshanba)"
        numbers = [named.day, named.month]
    year, month_number = _stated_month(as_text(above)) or month or (None, 0)
    if len(numbers) == 2:
        month_number = numbers[1]
    if len(numbers) not in (1, 2) or not 1 <= month_number <= 12:
        return None
    # Attendance is always of the past: a month without a year is the last one of that name.
    year = year or today.year - (month_number > today.month)
    try:
        return date(year, month_number, numbers[0])
    except ValueError:
        return None


# --- Reading ----------------------------------------------------------------------------------------------

YearMonth = tuple[int, int]


def _months_of(days: Iterable[date]) -> frozenset[YearMonth]:
    return frozenset((day.year, day.month) for day in days)


@dataclass(frozen=True, slots=True, eq=False)
class _Row:
    """What one row of the file says about one student."""

    sheet: str
    number: int
    group: VoucherGroup
    name: ParsedName
    application_no: str
    days: Collection[date]  # the days it speaks for, with a lesson or without
    months: Collection[YearMonth]  # of which the file has all lessons of the group
    hours: Mapping[date, Hours]
    is_only: bool  # the student cannot have another row in this sheet


class _Groups:
    """The groups by code. "MAS-01" and «МАС-01» are the same group, as in the voucher list."""

    def __init__(self, ctx: ImportContext) -> None:
        self._db, self._batch_id = ctx.db, ctx.batch.id
        self._find_course = cache(ctx.dictionaries.courses.find)
        stored = ctx.db.scalars(select(VoucherGroup).order_by(VoucherGroup.id.desc()))
        self._by_code = {group_key(group.code): group for group in stored}
        self._directions: dict[VoucherGroup, str] = {}
        self._outdated = history(ctx, "groups").outdated
        self.used: set[VoucherGroup] = set()
        self._opened: list[VoucherGroup] = []

    def find(self, record: Record, *, may_be_new: bool = True) -> VoucherGroup | None:
        """The group of a row, created if it is new. None when the row names no group, or no known one."""
        code = record.text("group")[: VoucherGroup.code.type.length]
        key = group_key(code)
        group = self._by_code.get(key)
        if not key or (group is None and not may_be_new):
            return None
        if group is None:
            group = self._by_code[key] = VoucherGroup(code=code, import_batch_id=self._batch_id)
            self._db.add(group)
            self._opened.append(group)
        self.used.add(group)
        direction = record.text("direction")
        if direction and group not in self._directions:
            self._directions[group] = direction
            course_id = self._find_course(direction)
            # An unknown text does not replace a known course, unless this file has told that one, too.
            if course_id or not group.course_id or group.import_batch_id in self._outdated:
                group.raw_direction, group.course_id = direction, course_id
        return group

    @property
    def opened(self) -> set[int]:
        """Ids of the new groups, known once they are saved."""
        return {group.id for group in self._opened}

    @property
    def unknown_courses(self) -> int:
        return sum(self._find_course(direction) is None for direction in self._directions.values())

    def save(self) -> None:
        for group in self.used:
            if self._db.is_modified(group):
                group.import_batch_id = self._batch_id
        self._db.flush()


class _Reader:
    """Everything the workbook says, before any student is looked up in the database."""

    def __init__(self, ctx: ImportContext) -> None:
        self._db, self._report = ctx.db, ctx.report
        self._today = local_today()
        self._lesson = Decimal(ctx.options[LESSON_HOURS])
        self.groups = _Groups(ctx)
        self.rows: list[_Row] = []
        self._without_hours: list[tuple[str, Record, Collection[date], Collection[YearMonth], bool]] = []
        self.held_hours_given: set[VoucherGroup] = set()
        self._described: set[VoucherGroup] = set()  # groups with a row of their own
        # Whom refused rows may have been about: anybody of these names, or anybody in these groups.
        self.refused_names: set[str] = set()
        self.unnamed_in: set[VoucherGroup] = set()
        self.sheets: list[str] = []
        self.skipped: list[str] = []
        self._contents: set[int] = set()  # what the sheets say, as hashes

    def read(self, table: MappedTable) -> None:
        """Read a sheet according to its shape. One with neither attendance nor groups is left out."""
        before = len(self.rows), len(self._without_hours)
        if self._read_by_shape(table):
            self.sheets.append(table.name)
            self._check_content(table, *before)
        else:
            self.skipped.append(table.name)

    def _check_content(self, table: MappedTable, first: int, first_idle: int) -> None:
        """Two mistakes that no single cell shows. A copy of a sheet would double all hours, and a sheet that
        marks nobody but the absent says that all others had no lesson either.

        "Nazariya" and "Amaliyot" are two lessons of one day and no copies, even if the same people came."""
        rows, idle = self.rows[first:], self._without_hours[first_idle:]
        has_days = bool(rows) or any(days for _, _, days, _, _ in idle)
        if has_days and all(hours == 0 for row in rows for hours in row.hours.values()):
            self._report.note(table.table.first_row - 1, "only_absences", "hours", sheet=table.name)
        if not rows:
            return
        lines = ((row.group, row.name.raw, row.application_no, frozenset(row.hours.items())) for row in rows)
        content = hash((_subject(table.name), frozenset(Counter(lines).items())))
        if content in self._contents:
            self._report.skipped += len(rows) + len(idle)
            self._report.note(None, "sheet_copied", "day", sheet=table.name)
            del self.rows[first:], self._without_hours[first_idle:]
        self._contents.add(content)

    def _read_by_shape(self, table: MappedTable) -> bool:
        if table.has("group", "name", "day", "hours"):
            self._read_long(table)
        elif table.has("group", "name") and (columns := day_columns(table.table, self._today)):
            if not any(day for _, day in columns):
                self._report.fail(table.table.first_row - 1, "month_unknown", "day", sheet=table.name)
                return False
            self._read_wide(table, columns)
        elif table.has("group", "name", "hours"):  # totals of the students: the days are what counts here
            self._report.fail(table.table.first_row - 1, "days_missing", "day", sheet=table.name)
            return False
        elif table.has("group") and any(map(table.has, ("direction", *_GROUP_DATES, *_GROUP_HOURS))):
            self._read_groups(table)
        else:
            return False
        return True

    def _read_wide(self, table: MappedTable, columns: Iterable[tuple[Header, date | None]]) -> None:
        """A row per student. An empty cell means no lesson, not absence."""
        header_row = table.table.first_row - 1
        days = {header.key: day for header, day in columns if self._can_be_lesson(day)}
        useless = {header.key: (header.title, day) for header, day in columns if header.key not in days}
        covered = frozenset(days.values())
        months = _months_of(covered)
        if _has_gap(table.table):
            self._report.note(header_row, "hidden_columns", "day", sheet=table.name)
            months = frozenset()
        cells = {key: key for key in (*days, *useless)}
        for record in table.table.records(table.columns | cells):
            is_student = bool(record.text("name"))  # not the weekdays below the days
            for key in [key for key in useless if is_student and self._claims_hours(record.get(key))]:
                title, day = useless.pop(key)  # once is enough, not in every row
                is_late = day is not None and day > self._today
                code = "day_in_future" if is_late else "date_invalid"
                self._report.note(header_row, code, "day", sheet=table.name, day=title)
            values = [(day, cell) for key, day in days.items() if (cell := record.get(key)) is not None]
            self._take(table, record, covered, months, values, is_only=True)

    def _read_long(self, table: MappedTable) -> None:
        """A row per student and day; two rows of one day are two lessons."""
        for record in table.records():
            day, cell = parse_date(record.get("day")), record.get("hours")
            if self._can_be_lesson(day):
                cells = [] if cell is None else [(day, cell)]
                self._take(table, record, (day,), _months_of((day,)), cells, is_only=False)
            elif self._claims_hours(cell):
                is_late = day is not None and day > self._today
                self._refuse(table, record, "day_in_future" if is_late else "date_invalid", "day")
            else:
                self._report.skipped += 1

    def _can_be_lesson(self, day: date | None) -> TypeGuard[date]:
        return day is not None and self._today - MAX_AGE < day <= self._today

    def _claims_hours(self, cell: Cell) -> bool:
        """Plans are often filled in with zeros up to the last day; that says nothing about anybody."""
        return cell is not None and _hours(cell, self._lesson) != 0

    def _take(
        self,
        table: MappedTable,
        record: Record,
        days: Collection[date],
        months: Collection[YearMonth],
        cells: Collection[tuple[date, Cell]],
        *,
        is_only: bool,
    ) -> None:
        """Remember the row of a student, or say what is missing in it."""
        name = _full_name(record)
        hours: dict[date, Hours] = {}
        for day, cell in cells:
            value = _hours(cell, self._lesson)
            hours[day] = _together(hours[day], value) if day in hours else value
        is_nobody = not (record.text("name") or any(hours.values()))
        if is_nobody or _TOTAL.search(normalize_text(record.text("name"))):
            self._report.skipped += 1  # weekdays below the days, a line of totals
        elif not cells:
            self._without_hours.append((table.name, record, days, months, is_only))
        elif not name.key:
            self._refuse(table, record, "no_name", "name")
            self._doubt_group(record)
        elif _is_shortened(name) and not record.text("application_no"):
            self._refuse(table, record, "name_shortened", "name")
            self._doubt_group(record)
        elif (group := self.groups.find(record)) is None:
            self._refuse(table, record, "no_group", "group")
        else:
            for day in (day for day, value in hours.items() if value is None):
                self._report.note(record.row, "hours_invalid", "hours", sheet=table.name, day=as_text(day))
            self._add(table.name, record, group, days, months, hours, is_only)

    def _add(
        self,
        sheet: str,
        record: Record,
        group: VoucherGroup,
        days: Collection[date],
        months: Collection[YearMonth],
        hours: Mapping[date, Hours],
        is_only: bool,
    ) -> None:
        name, number = _full_name(record), record.text("application_no")
        self.rows.append(_Row(sheet, record.row, group, name, number, days, months, hours, is_only))

    def finish(self) -> None:
        """Take the students without any hours: whoever never came is in the group all the same.

        Only groups known from other rows count here. Otherwise a signature below the table, "Direktor" and a
        name, would become a group with one student.
        """
        for sheet, record, days, months, is_only in self._without_hours:
            group = self.groups.find(record, may_be_new=False)
            name = _full_name(record)
            if group and name.key and not _is_shortened(name):  # "Karimova D." is a signature
                self._add(sheet, record, group, days, months, {}, is_only)
            else:
                self._report.skipped += 1
        self.groups.save()

    def _refuse(self, table: MappedTable, record: Record, code: str, column: str) -> None:
        self._report.fail(record.row, code, column, sheet=table.name)
        self.refused_names.add(_full_name(record).key)

    def _doubt_group(self, record: Record) -> None:
        """A refused row may have been about anybody in its group."""
        if group := self.groups.find(record, may_be_new=False):
            self.unnamed_in.add(group)

    def _read_groups(self, table: MappedTable) -> None:
        """A row per group. If a group has several, the first one counts."""
        for record in table.records():
            group = self.groups.find(record)
            if group is None:
                self._report.fail(record.row, "no_group", "group", sheet=table.name)
                continue
            is_first = group not in self._described
            if is_first:
                self._described.add(group)
                self._read_facts(table, record, group)
            if is_first and group in self._db.new:
                self._report.new += 1
            elif is_first and self._db.is_modified(group):
                self._report.updated += 1
            else:
                self._report.skipped += 1

    def _read_facts(self, table: MappedTable, record: Record, group: VoucherGroup) -> None:
        """Dates and hours of a group. What the file does not say stays as it is stored.

        Zero hours are a column that nobody fills in: with a plan of 0 a group would be finished at once.
        """
        for field in (*_GROUP_DATES, *_GROUP_HOURS):
            cell = record.get(field)
            if cell is None:
                continue
            value = parse_date(cell) if field in _GROUP_DATES else _group_hours(cell)
            if value is None:
                code = "date_invalid" if field in _GROUP_DATES else "hours_invalid"
                self._report.note(record.row, code, field, sheet=table.name)
            elif value:
                setattr(group, field, value)
                if field == "held_hours":
                    self.held_hours_given.add(group)


def _subject(sheet: str) -> str:
    """What the name of a sheet says besides the month and that it is a copy: "Dekabr (2)", "Dekabr nusxa"."""
    return normalize_text(_COPY.sub(" ", sheet_label(sheet) or ""))


def _is_shortened(name: ParsedName) -> bool:
    return not name.has_surname and _INITIAL.search(name.raw) is not None


def _group_hours(cell: Cell) -> Decimal | None:
    number = parse_number(cell)
    return round(number, 2) if number is not None and 0 <= number <= MAX_GROUP_HOURS else None


def _full_name(record: Record) -> ParsedName:
    return parse_name(" ".join(map(record.text, ("last_name", "name", "middle_name"))))


# --- Students ---------------------------------------------------------------------------------------------


@dataclass(slots=True, eq=False)
class _Student:
    """A citizen of our institution, as far as it takes to recognise them."""

    name: ParsedName
    course_id: int | None
    group_id: int | None  # the present group
    groups: set[int]  # and the earlier ones
    id: int = 0
    is_active: bool = True
    is_rejected: bool = False
    is_from_list: bool = False  # known from the voucher list, not only from attendance
    # It was an earlier reading of this very file that has put the student into the present group.
    is_put_by_file: bool = False
    added: VoucherCitizen | None = None  # set when this import adds the student


class _Students:
    """Finds the citizen behind a name in a group. Whoever is not in the system yet is added."""

    def __init__(self, ctx: ImportContext, attended: Iterable[tuple[int, int]], earlier: History) -> None:
        """`attended` are pairs of a citizen and a group from the stored attendance."""
        self._db, self._batch_id = ctx.db, ctx.batch.id
        self._earlier = earlier
        self._by_group: defaultdict[int, list[_Student]] = defaultdict(list)
        self._by_name: defaultdict[str, list[_Student]] = defaultdict(list)
        self._by_number: dict[str, _Student] = {}
        self._by_row_key: dict[str, _Student] = {}
        self._found: dict[tuple[VoucherGroup, str, str], _Student | None] = {}
        self.by_id: dict[int, _Student] = {}
        self.added: list[_Student] = []
        self.unproven = 0  # added ones who are perhaps in the voucher list
        self.followed: dict[Pair, _Student] = {}  # former row in the list and group -> present row
        self._load()
        for citizen_id, group_id in attended:
            if citizen_id in self.by_id:
                self.by_id[citizen_id].groups.add(group_id)
        for student in self.by_id.values():
            for group_id in student.groups:
                self._by_group[group_id].append(student)

    def _load(self) -> None:
        names = ("id", "row_key", "raw_name", "application_no", "course_id", "group_id", "origin")
        more = ("is_active", "status_code", "import_batch_id")
        columns = (getattr(VoucherCitizen, name) for name in (*names, *more))
        is_ours = VoucherCitizen.is_ours | (VoucherCitizen.origin == CitizenOrigin.ATTENDANCE)
        for row in self._db.execute(select(*columns).where(is_ours).order_by(VoucherCitizen.id)):
            student = _Student(
                name=parse_name(row.raw_name),
                course_id=row.course_id,
                group_id=row.group_id,
                groups={row.group_id} - {None},
                id=row.id,
                is_active=row.is_active,
                is_rejected=row.status_code == VoucherStatus.RAD_ETILGAN,
                is_from_list=row.origin == CitizenOrigin.VOUCHER,
                is_put_by_file=row.import_batch_id in self._earlier.outdated
                and row.id not in self._earlier.vouched,
            )
            self.by_id[row.id] = self._by_row_key[row.row_key] = student
            self._by_name[student.name.key].append(student)
            if number := normalize_text(row.application_no or ""):
                self._by_number[number] = student

    def other_owner(self, row: _Row) -> _Student | None:
        """The owner of the row's application number, when not a word of the two names is the same. Numbers
        that have slipped by a line would give everybody the hours of the neighbour."""
        owner = self._by_number.get(normalize_text(row.application_no))
        return owner if owner and _words(owner.name).isdisjoint(_words(row.name)) else None

    def has_lookalike(self, student: _Student) -> bool:
        """Is there somebody else in the group whose name differs by a letter? Perhaps it is one person."""
        others = self._by_group[student.group_id or 0]
        return any(
            other is not student and name_similarity(other.name, student.name) >= ONE_SLIP for other in others
        )

    def find(self, row: _Row) -> _Student | None:
        """The student of a row; None when it could be several people."""
        key = (row.group, row.name.raw, row.application_no)
        if key not in self._found:
            self._found[key] = self._look_up(row)
        return self._found[key]

    def _look_up(self, row: _Row) -> _Student | None:
        row_key = _row_key(row)
        number = normalize_text(row.application_no)
        if known := self._by_number.get(number) or self._by_row_key.get(row_key):
            return known
        namesakes = [student for student in self._by_name[row.name.key] if _agree(student.name, row.name)]
        members = [student for student in namesakes if row.group.id in student.groups]
        joining = [student for student in namesakes if _may_join(student, row)]
        # Whoever is gone from the list stands there perhaps under a corrected day: then the lessons follow.
        are_gone = all(student.is_from_list and not student.is_active for student in members)
        if fitting := (are_gone and joining) or members:
            student = _likeliest(fitting, row) or _likeliest(members, row)
            if student and student not in members and len(members) == 1:
                self.followed[members[0].id, row.group.id] = student
            return student
        self.unproven += any(_is_unproven(student, row) for student in namesakes)
        return self._add(row, row_key)

    def _add(self, row: _Row, row_key: str) -> _Student:
        """Only people of the system can be in a group, so the next voucher list will tell more about them."""
        name, group = row.name, row.group
        citizen = VoucherCitizen(
            row_key=row_key,
            origin=CitizenOrigin.ATTENDANCE,
            is_ours=True,
            raw_name=name.raw,
            full_name=name.full_name,
            last_name=name.last,
            first_name=name.first,
            middle_name=name.middle,
            name_key=name.key,
            name_level=name.level,
            raw_direction=group.raw_direction,
            course_id=group.course_id,
            group_id=group.id,
            import_batch_id=self._batch_id,
        )
        student = _Student(name, group.course_id, group.id, {group.id}, added=citizen)
        self._by_row_key[row_key] = student
        self._by_name[name.key].append(student)
        self._by_group[group.id].append(student)
        self.added.append(student)
        return student

    def save(self) -> None:
        """Give the added ones their ids."""
        citizens = [(student, student.added) for student in self.added if student.added]
        self._db.add_all(citizen for _, citizen in citizens)
        self._db.flush()
        for student, citizen in citizens:
            student.id = citizen.id
            self.by_id[citizen.id] = student


def _row_key(row: _Row) -> str:
    parts = ("attendance", value_key(row.group.code), row.name.key, row.name.middle_key)
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def _words(name: ParsedName) -> set[str]:
    return {*name.key.split(), name.middle_key} - {""}


def _agree(a: ParsedName, b: ParsedName) -> bool:
    """Namesakes are told apart by the father's name; one who has none in the file may be any of them."""
    return name_similarity(a, b) == 1 if a.has_surname else a.middle_key == b.middle_key


def _may_join(student: _Student, row: _Row) -> bool:
    """Is it the same person, although not yet in this group? The name alone does not prove it.

    The course must be the same. If it is not known, or if the student already has a group, the father's name
    has to be there, too. Whoever is gone from the voucher list is not there to be found.
    """
    if student.is_from_list and not student.is_active:
        return False
    same_father = bool(student.name.middle_key and row.name.middle_key)
    courses = {student.course_id, row.group.course_id}
    if None in courses:
        return same_father
    has_group = student.group_id is not None and not student.is_put_by_file
    return len(courses) == 1 and (same_father or not has_group)


def _is_unproven(student: _Student, row: _Row) -> bool:
    """A namesake in the voucher list who would be the one if only the course of both were known."""
    is_unknown = None in (student.course_id, row.group.course_id)
    return is_unknown and student.is_from_list and student.is_active


def _likeliest(students: list[_Student], row: _Row) -> _Student | None:
    """The only one of several namesakes to whom it applies; None when they cannot be told apart.

    In this order: written the same way, the same father, still in the voucher list, not refused there, not
    in another group. The last three tell apart the applications of one person.
    """
    signs: tuple[Callable[[_Student], bool], ...] = (
        lambda student: student.name.full_name == row.name.full_name,
        lambda student: bool(student.name.middle_key and row.name.middle_key),
        lambda student: student.is_active,
        lambda student: not student.is_rejected,
        lambda student: student.is_put_by_file or student.group_id in (None, row.group.id),
    )
    for is_better in signs:
        if len(students) > 1:
            students = [student for student in students if is_better(student)] or students
    return students[0] if len(students) == 1 else None


# --- Writing ----------------------------------------------------------------------------------------------

Pair = tuple[int, int]  # ids of a citizen and a group


class _Writer:
    """Brings the stored attendance of the file's groups in line with the file."""

    def __init__(self, ctx: ImportContext, reader: _Reader) -> None:
        self._ctx, self._db, self._report, self._batch_id = ctx, ctx.db, ctx.report, ctx.batch.id
        self._reader = reader
        self._days = history(ctx, "days")  # what earlier readings of this file have brought
        self._is_full: bool = ctx.options[FULL_SNAPSHOT]
        self._is_confirmed: bool = ctx.options.get(CONFIRMED, False)
        self._groups = {row.group.id: row.group for row in reader.rows}
        self._complete = {(row.group.id, *month) for row in reader.rows for month in row.months}
        self._stored = self._load()  # as it was before this import
        self._students = _Students(ctx, self._stored, history(ctx, "students"))
        self._rows: list[tuple[_Row, _Student]] = []
        self._listed: defaultdict[Pair, list[Collection[date]]] = defaultdict(list)
        self._given: defaultdict[Pair, dict[date, Hours]] = defaultdict(dict)
        self._removed: defaultdict[Pair, set[date]] = defaultdict(set)
        self._taken_back: set[Pair] = set()  # who has lost days that only a wrong column had given

    def _load(self) -> dict[Pair, dict[date, tuple[int, Decimal]]]:
        """Stored days of the file's groups: id of the row and hours.

        A wrong column has perhaps put the days into other groups, so those that only an earlier reading of
        this file has brought are looked for everywhere.
        """
        stored: defaultdict[Pair, dict[date, tuple[int, Decimal]]] = defaultdict(dict)
        columns = (
            Attendance.citizen_id,
            Attendance.group_id,
            Attendance.day,
            Attendance.id,
            Attendance.hours,
        )
        places = [Attendance.group_id.in_(ids) for ids in chunked(self._groups)]
        places += [Attendance.id.in_(ids) for ids in chunked(self._days.only_here)]
        for place in places:
            for citizen_id, group_id, day, id_, hours in self._db.execute(select(*columns).where(place)):
                stored[citizen_id, group_id][day] = (id_, hours)
        return dict(stored)

    def write(self) -> None:
        self._find_students()
        self._sum_up()
        self._save_hours()
        moved = self._move_students()
        self._save_held_hours()
        self._count_rows(moved)
        students = {student for _, student in self._rows}
        self._report.summary |= {
            "is_part": not self._is_full,
            "students": len(students),
            "new_students": len(self._students.added),
            "maybe_doubled": self._students.unproven,
            "not_in_list": sum(student.is_from_list and not student.is_active for student in students),
        }
        lessons = [day for days in self._given.values() for day, hours in days.items() if hours]
        if lessons:
            self._report.summary["last_day"] = max(lessons).isoformat()
        self._take_notes(students)
        groups = self._reader.groups
        close_wrong_groups(self._ctx, groups.opened, {group.id for group in groups.used})

    def _take_notes(self, students: Collection[_Student]) -> None:
        """For the next reading of this file, if a column turns out to be wrong."""
        known = {
            id_
            for pair, stored in self._stored.items()
            for day, (id_, _) in stored.items()
            if self._given.get(pair, {}).get(day) is not None
        }
        take_note(self._ctx, added_by(self._ctx, Attendance, known), known, "days")
        added = {student.id for student in self._students.added}
        take_note(self._ctx, added, {student.id for student in students}, "students")

    def _find_students(self) -> None:
        """Link the rows to citizens. Refused: rows that may be about several people, and a second row of the
        same student in a sheet.

        A second spelling in one sheet is always refused: "Normatova" and "Nurmatova" may be one person typed
        twice, but also two people whose hours must not be added up.
        """
        spellings: dict[tuple[str, int, _Student | None], str] = {}
        for row in self._reader.rows:
            if owner := self._students.other_owner(row):
                self._report.fail(row.number, "number_of_another", "application_no", sheet=row.sheet)
                self._reader.refused_names |= {row.name.key, owner.name.key}
                continue
            count = len(self._students.added)
            student = self._students.find(row)
            place, spelling = (row.sheet, row.group.id, student), row.name.full_name
            is_first = place not in spellings
            if student and (is_first or (not row.is_only and spellings[place] == spelling)):
                spellings[place] = spelling
                self._rows.append((row, student))
                if len(self._students.added) > count and self._students.has_lookalike(student):
                    self._report.note(row.number, "similar_student", "name", sheet=row.sheet)
                continue
            code = "student_repeated" if student else "student_ambiguous"
            self._report.fail(row.number, code, "name", sheet=row.sheet)
            self._reader.refused_names.add(row.name.key)
        self._students.save()
        for (former, group_id), student in self._students.followed.items():
            lessons = Attendance.citizen_id == former, Attendance.group_id == group_id
            self._db.execute(update(Attendance).where(*lessons).values(citizen_id=student.id))
            self._stored[student.id, group_id] = self._stored.pop((former, group_id), {})

    def _sum_up(self) -> None:
        """Hours per day over all rows and sheets: two lessons on one day are added.

        The same days on two sheets are two subjects or a forgotten copy, so the user is told about them.
        """
        first_sheet: dict[Pair, str] = {}
        overlapping: dict[str, None] = {}
        for row, student in self._rows:
            pair = (student.id, row.group.id)
            self._listed[pair].append(row.days)
            total = self._given[pair]
            if first_sheet.setdefault(pair, row.sheet) != row.sheet and total.keys() & row.hours.keys():
                overlapping[row.sheet] = None
            for day, hours in row.hours.items():
                before = total.get(day, Decimal(0))
                total[day] = _together(before, hours)
                if total[day] is None and before is not None and hours is not None:
                    self._report.note(row.number, "hours_invalid", "hours", sheet=row.sheet, day=as_text(day))
        for sheet in overlapping:
            self._report.note(None, "same_days_twice", "day", sheet=sheet)

    def _save_hours(self) -> None:
        struck_out = list(self._struck_out())
        self._ask_about_loss(sum(id_ not in self._days.only_here for id_ in struck_out))
        for ids in chunked(struck_out):
            self._db.execute(delete(Attendance).where(Attendance.id.in_(ids)))
        self._report.summary |= {
            "days_new": self._write(insert(Attendance), self._new_days()),
            "days_updated": self._write(update(Attendance), self._changed_days()),
            "days_removed": len(struck_out),
        }

    def _ask_about_loss(self, missing: int) -> None:
        """A week taken for a whole month would wipe out the other weeks: ask before so much disappears."""
        if missing <= SMALL_LOSS or self._is_confirmed:
            return
        months = {(day.year, day.month) for days in self._removed.values() for day in days}
        stored = sum(
            (day.year, day.month) in months and id_ not in self._days.only_here
            for days in self._stored.values()
            for day, (id_, _) in days.items()
        )
        if missing > stored * MAX_LOSS:
            raise ImportQuestion("looks_partial", missing=missing, stored=stored)

    def _write(self, statement: Executable, rows: Iterable[dict[str, Any]]) -> int:
        count = 0
        for chunk in chunked(rows):
            self._db.execute(statement, chunk)
            count += len(chunk)
        return count

    def _new_days(self) -> Iterator[dict[str, Any]]:
        for (citizen_id, group_id), days in self._given.items():
            stored = self._stored.get((citizen_id, group_id), {})
            for day, hours in days.items():
                if hours is not None and day not in stored:
                    yield {
                        "citizen_id": citizen_id,
                        "group_id": group_id,
                        "day": day,
                        "hours": hours,
                        "import_batch_id": self._batch_id,
                    }

    def _changed_days(self) -> Iterator[dict[str, Any]]:
        for pair, stored in self._stored.items():
            for day, hours in self._given.get(pair, {}).items():
                if hours is not None and day in stored and stored[day][1] != hours:
                    yield {"id": stored[day][0], "hours": hours, "import_batch_id": self._batch_id}

    def _struck_out(self) -> Iterator[int]:
        """Ids of stored days on which there was no lesson after all, or not for this student."""
        only_here = self._days.only_here
        for pair, stored in self._stored.items():
            given = self._given.get(pair, {})
            for day, (id_, _) in stored.items():
                if id_ in only_here and given.get(day) is None:
                    self._taken_back.add(pair)  # nobody but the wrong reading has ever said so
                elif day in given or not self._is_denied(pair, day):
                    continue
                self._removed[pair].add(day)
                yield id_

    def _is_denied(self, pair: Pair, day: date) -> bool:
        """Does the file say that these hours do not exist, or does it only not mention them?"""
        if any(day in days for days in self._listed.get(pair, ())):
            return True
        is_full = self._is_full and (pair[1], day.year, day.month) in self._complete
        return is_full and not self._is_in_doubt(pair)

    def _is_in_doubt(self, pair: Pair) -> bool:
        """A refused row was perhaps about this student."""
        student = self._students.by_id.get(pair[0])
        return self._groups.get(pair[1]) in self._reader.unnamed_in or (
            student is not None and student.name.key in self._reader.refused_names
        )

    def _move_students(self) -> set[Pair]:
        """Bring the present groups up to date. Returns the pairs that are new."""
        listed: defaultdict[int, list[int]] = defaultdict(list)
        for citizen_id, group_id in self._listed:
            listed[citizen_id].append(group_id)
        deprived = {citizen_id for citizen_id, _ in self._taken_back}
        affected = [
            student
            for student in self._students.by_id.values()
            if student.id in listed
            or student.group_id in self._groups
            or student.is_put_by_file
            or student.id in deprived
        ]
        lessons = self._last_lessons([student.id for student in affected])
        changes: list[dict[str, Any]] = []
        for student in affected:
            place = self._place(student, listed.get(student.id, ()), lessons.get(student.id, {}))
            if place != (student.group_id, student.is_active):
                values = {"group_id": place[0], "is_active": place[1], "import_batch_id": self._batch_id}
                changes.append({"id": student.id, **values})
        self._write(update(VoucherCitizen), changes)
        self._report.summary["left_out"] = sum(change["group_id"] is None for change in changes)
        return {(change["id"], change["group_id"]) for change in changes}

    def _place(
        self, student: _Student, listed: Collection[int], last: Mapping[int, date]
    ) -> tuple[int | None, bool]:
        """The present group of a student, and whether the student still counts.

        `listed` are the groups that have the student in this file, `last` the days of the last lessons by
        group. The group with the latest lesson wins. Whoever has neither a row nor a lesson left is out: a
        name that was misspelt would otherwise stay there for ever, as a student who never came.
        """
        present, is_active = student.group_id, student.is_active
        has_left = present is None or self._has_left(student, present, last)
        if listed:
            latest = max(listed, key=lambda group_id: last.get(group_id, date.min))
            is_later = date.min < last.get(present or 0, date.min) < last.get(latest, date.min)
            moves = has_left or is_later
            return latest if moves else present, is_active or not student.is_from_list
        # The voucher list knows students who never came. Only whom attendance has brought here can be out.
        is_brought = (
            not student.is_from_list or student.is_put_by_file or (student.id, present) in self._removed
        )
        if has_left and is_brought:
            return None, is_active and (student.is_from_list or bool(last))
        return present, is_active

    def _has_left(self, student: _Student, present: int, last: Mapping[int, date]) -> bool:
        """The file has the present group without the student, and no lesson there is left.

        About a group that it does not have the file says nothing. But if nothing except an earlier reading of
        this file has put the student there, then it was a wrong column.
        """
        pair = (student.id, present)
        if pair in self._listed or present in last:
            return False
        if present not in self._groups:
            return student.is_put_by_file or pair in self._taken_back
        is_silent = not (self._is_full or student.is_put_by_file or pair in self._taken_back)
        return not is_silent and not self._is_in_doubt(pair)

    def _last_lessons(self, citizen_ids: Iterable[int]) -> dict[int, dict[int, date]]:
        """Citizen -> group -> day of the last stored lesson."""
        last: defaultdict[int, dict[int, date]] = defaultdict(dict)
        columns = (Attendance.citizen_id, Attendance.group_id)
        for ids in chunked(citizen_ids):
            query = select(*columns, func.max(Attendance.day)).where(Attendance.citizen_id.in_(ids))
            for citizen_id, group_id, day in self._db.execute(query.group_by(*columns)):
                last[citizen_id][group_id] = day
        return last

    def _save_held_hours(self) -> None:
        """Hours held so far: given by the file, or else the longest attendance of every lesson day."""
        others = {group_id for _, group_id in self._taken_back} - self._groups.keys()
        groups = self._groups | {id_: self._db.get_one(VoucherGroup, id_) for id_ in others}
        held: dict[int, Decimal] = {}
        for ids in chunked(groups):
            longest = (
                select(Attendance.group_id, func.max(Attendance.hours).label("hours"))
                .where(Attendance.group_id.in_(ids))
                .group_by(Attendance.group_id, Attendance.day)
                .subquery()
            )
            query = select(longest.c.group_id, func.sum(longest.c.hours)).group_by(longest.c.group_id)
            held |= dict(self._db.execute(query).tuples().all())
        for group_id, group in groups.items():
            if group not in self._reader.held_hours_given:
                group.held_hours = held.get(group_id, Decimal(0))
        self._reader.groups.save()

    def _count_rows(self, moved: Collection[Pair]) -> None:
        """Every row is new, updated, unchanged or, when none of its hours could be read, wrong."""
        report = self._report
        for row, student in self._rows:
            pair = (student.id, row.group.id)
            stored, given = self._stored.get(pair, {}), self._given[pair]
            days = [day for day in row.hours if given[day] is not None]
            new_days = sum(day not in stored for day in days)
            if row.hours and not days:
                report.failed += 1
            elif new_days == len(days) and (days or student.added):
                report.new += 1
            elif (
                new_days
                or any(stored[day][1] != given[day] for day in days)
                or any(day in row.days for day in self._removed.get(pair, ()))
                or pair in moved
            ):
                report.updated += 1
            else:
                report.skipped += 1
