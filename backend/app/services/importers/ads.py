"""Advertising costs: the report that the owner exports from Meta Ads Manager (TZ 2.6, 4.9).

A stored row is what one advert did on one day; a less detailed report gives one row per ad set or campaign.
Two things matter more than all others. No money is counted twice: a report may hold sums of its own rows,
split an advert by age or placement, or repeat days that were imported at another level. And nothing is
guessed: an amount for several days belongs to no single day, and results that are no leads are not stored as
leads. The names of the columns and where they were checked are listed in docs/IMPORT.md.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import NamedTuple

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.chunks import chunked
from app.models import AdSpend, Course
from app.models.enums import ImportKind
from app.services.dictionaries import entries
from app.services.importers.base import ImportContext, ImportFailed, ImportReport
from app.services.importers.mapping import FieldSpec, MappedTable, TabularImporter, open_mapped
from app.services.importers.snapshot import Values, upsert
from app.services.importers.tabular import Cell, Record, Row, parse_date, parse_number
from app.services.normalize import COURSE_NOISE, DictionaryIndex, normalize_text

# Titles of columns in English, in Russian and, for tables made by hand, in Uzbek.
_DAY = r"^(day|den|kun|sana|date|data)$"
_STARTS = r"^reporting starts$|\bnach\w* .*\botch|\botch\w* .*\bnach|\bhisobot\w* .*\bbosh"
_ENDS = (
    r"^reporting ends$|\b(okonch|konets|kontsa)\w* .*\botch|\botch\w* .*\b(okonch|zakanch)"
    r"|\bhisobot\w* .*\b(tug|oxir)"
)
_SPENT = r"^(amount spent|summa zatrat|summa rasxodov|potrachennaya summa)\b"
_AD_SET = r"^(ad ?set name|nazvaniye gruppi obyavleniy)$"
_LINK_CLICKS = r"^(link clicks|kliki (po ssilke|na ssilku))$"
_ALL_CLICKS = r"^(clicks all|kliki vse)$"

_CURRENCY = re.compile(r"\(([A-Z]{3})\)")  # "Amount spent (USD)"
_LEADS = re.compile(r"\b(lead|lid)")  # "Leads (form)", "actions:onsite_conversion.lead_grouped", "Лиды"
_SLASHES = re.compile(r"(\d{1,2})/(\d{1,2})/\d")
_RANGE = re.compile(r"\s+[-–—]\s+")  # "2026-12-01 - 2026-12-07"

_NOTHING = frozenset({"", "-", "–", "—"})
_NOTHING_OR_ZERO = _NOTHING | {"0"}
_COUNTS = ("impressions", "clicks", "leads", "results")

CENT = Decimal("0.01")
# A larger value of one row is an ID in the wrong column, and PostgreSQL would refuse the whole import.
MAX_SPEND = 10**12
MAX_COUNT = 10**8
MAX_NAME = 400  # characters: longer texts do not fit into the index of the table
MAX_LISTED = 50

# In the name of a campaign this is the form of the advert, although leads mean "Videomontaj" by it.
_FORMAT_WORDS = frozenset({"video"})


class AdsImporter(TabularImporter):
    kind = ImportKind.ADS
    fields = (
        FieldSpec("day", (_DAY, _STARTS), kind="date", required=True),
        FieldSpec("last_day", (_ENDS,), kind="date"),
        FieldSpec(
            "campaign",
            (r"^(campaign name|nazvaniye kampanii|kampaniya nomi)$", r"^(campaign|kampaniya)$"),
            required=True,
        ),
        FieldSpec("ad_set", (_AD_SET, r"^(ad ?set|gruppa obyavleniy|(elonlar )?guruhi?)( nomi)?$")),
        FieldSpec("ad", (r"^(ad name|nazvaniye obyavleniya)$", r"^(ad|obyavleniye|elon)( nomi)?$")),
        FieldSpec("spend", (_SPENT, r"^sarf", r"^(spend|cost|rasxod\w*)$"), kind="number", required=True),
        FieldSpec("currency", (r"\bcurrency\b|^valyuta",)),
        FieldSpec("impressions", (r"^(impressions|pokazi)$|^korsatish",), kind="number"),
        FieldSpec("clicks", (_LINK_CLICKS, _ALL_CLICKS, r"^(clicks|kliki)$|^bosish"), kind="number"),
        FieldSpec(
            "leads",
            (
                r"^(leads|lidi|lidlar)( soni)?$",
                r"^((meta|on facebook) leads|leads form)$|^lidi (forma|meta|na facebook)$",
                r"^website leads$|^lidi s (veb )?sayta$",
            ),
            kind="number",
        ),
        FieldSpec("results", (r"^(results?|rezultati?|natija(lar)?)$",), kind="number"),
        FieldSpec(
            "result_type",
            (r"^(result type|tip rezultata|natija turi)$", r"^(result indicator|indikator rezultata)$"),
        ),
    )
    marker = (_SPENT, f"{_STARTS}|{_ENDS}", _AD_SET, f"{_LINK_CLICKS}|{_ALL_CLICKS}", r"^sarf|\breklama")

    def run(self, ctx: ImportContext) -> None:
        with open_mapped(ctx, self.fields) as source:
            tables = [table for table in source.tables if table.has("day", "campaign", "spend")]
            sheets = [table.name for table in tables]
            skipped = [*source.unreadable, *(t.name for t in source.tables if t.name not in sheets)]
            readers = [_SheetReader(table, ctx.report) for table in tables]
            found: dict[_Ad, _Numbers] = {}
            for reader in readers:
                # Sheets are not added up: a workbook may hold the same report twice, raw and formatted.
                found |= reader.read()
        if not found:
            periods = [reader.period for reader in readers if reader.period]
            if periods:
                raise ImportFailed("ads_not_daily", first=periods[0][0], last=periods[0][1])
            return  # nothing is changed; importers/service.py tells why a file has no usable row

        ads = _most_detailed(found)
        rows_read = sum(reader.rows for reader in readers)
        sum_rows = sum(reader.sums for reader in readers) + len(found) - len(ads)
        ctx.report.skipped += rows_read - len(ads)
        replaced = _remove_other_levels(ctx.db, ads)
        courses = _courses_of(ctx.db, ads)
        rows = {ad.row_key: _values(ad, numbers, courses[ad.place]) for ad, numbers in ads.items()}
        upsert(ctx, AdSpend, rows)
        without_course = sorted({ad.campaign for ad in ads if courses[ad.place] is None})
        ctx.report.summary |= {
            "sheets": sheets,
            "skipped_sheets": skipped,
            "first_day": min(ad.day for ad in ads).isoformat(),
            "last_day": max(ad.day for ad in ads).isoformat(),
            "spend": _spend_by_currency(rows.values()),
            "sum_rows": sum_rows,
            "merged_rows": rows_read - sum_rows - len(ads),
            "replaced_rows": replaced,
            "campaigns_without_course": without_course[:MAX_LISTED],
        }


# --- One row ----------------------------------------------------------------------------------------------


class _Ad(NamedTuple):
    """What a row is about; a name that the report does not give is None."""

    day: date
    campaign: str
    ad_set: str | None
    ad: str | None

    @property
    def place(self) -> tuple[str, str | None]:
        return self.campaign, self.ad_set

    @property
    def level(self) -> int:
        """0 for a whole campaign, 1 for an ad set, 2 or 3 for an advert without or with its ad set."""
        return (self.ad_set is not None) + 2 * (self.ad is not None)

    @property
    def row_key(self) -> str:
        parts = (self.day.isoformat(), self.campaign, self.ad_set or "", self.ad or "")
        return hashlib.sha256("\n".join(parts).encode()).hexdigest()


class _Numbers(NamedTuple):
    """What the report counts for an advert; None when it has no such column or the number is unclear."""

    currency: str
    spend: Decimal
    impressions: int | None
    clicks: int | None
    reported_leads: int | None

    def plus(self, part: _Numbers) -> _Numbers:
        return _Numbers(
            self.currency,
            self.spend + part.spend,
            _add(self.impressions, part.impressions),
            _add(self.clicks, part.clicks),
            _add(self.reported_leads, part.reported_leads),
        )


def _add(one: int | None, other: int | None) -> int | None:
    """With an unknown part the sum is unknown too."""
    return None if one is None or other is None else one + other


def _values(ad: _Ad, numbers: _Numbers, course_id: int | None) -> Values:
    spend = numbers.spend.quantize(CENT, ROUND_HALF_UP)
    return {**ad._asdict(), **numbers._asdict(), "spend": spend, "course_id": course_id}


# --- One sheet --------------------------------------------------------------------------------------------


class _WrongRow(Exception):
    """A row that cannot be used. It goes into the report, the others are imported."""

    def __init__(self, code: str, column: str) -> None:
        super().__init__(code)
        self.code = code
        self.column = column


class _SheetReader:
    """Reads the rows of one sheet."""

    def __init__(self, table: MappedTable, report: ImportReport) -> None:
        self.table = _with_all_campaigns(table)
        self.report = report
        self.title_currency = _currency_in_title(table)
        self.needs_end = _may_be_periods(table)
        self.day_first = _is_day_first(self.table)
        self.rows = 0  # rows that are not wrong
        self.sums = 0  # those of them that only add up others
        self.period: tuple[str, str | None] | None = None  # of the first row that is about several days

    def read(self) -> dict[_Ad, _Numbers]:
        """All rows by what they are about."""
        ads: dict[_Ad, _Numbers] = {}
        for record in self.table.records():
            try:
                self._take(record, ads)
            except _WrongRow as problem:
                self.report.fail(record.row, problem.code, problem.column, sheet=self.table.name)
            else:
                self.rows += 1
        return ads

    def _take(self, record: Record, ads: dict[_Ad, _Numbers]) -> None:
        """Add a row to the others. An advert split by age, placement or hour is put together again."""
        campaign, ad_set, ad = (_name(record, field) for field in ("campaign", "ad_set", "ad"))
        if not (campaign or ad_set or ad):
            self.sums += 1
            return
        if campaign is None:
            raise _WrongRow("campaign_missing", "campaign")
        about = _Ad(self._day(record), campaign, ad_set, ad)
        numbers = self._numbers(record)
        if about in ads:
            if ads[about].currency != numbers.currency:
                raise _WrongRow("currency_conflict", "currency")
            numbers = ads[about].plus(numbers)
        ads[about] = numbers

    def _day(self, record: Record) -> date:
        """The day of a row. An amount for several days is refused: how it was spread is not known."""
        cells = [record.get("day"), record.get("last_day")] if self.needs_end else [record.get("day")]
        parts = [part for cell in cells for part in (_RANGE.split(cell) if isinstance(cell, str) else [cell])]
        first, *others = map(self._date, parts)
        if first is None:
            raise _WrongRow("day_invalid", "day")
        for last in others:
            if last != first:
                self.period = self.period or (first.isoformat(), last.isoformat() if last else None)
                raise _WrongRow("row_not_daily", "day")
        return first

    def _date(self, cell: Cell) -> date | None:
        is_unclear = isinstance(cell, str) and _SLASHES.match(cell) and not self.day_first
        return None if is_unclear else parse_date(cell)

    def _numbers(self, record: Record) -> _Numbers:
        return _Numbers(
            currency=self._currency(record),
            spend=_spend(record),
            impressions=self._count(record, "impressions"),
            clicks=self._count(record, "clicks"),
            reported_leads=self._reported_leads(record),
        )

    def _currency(self, record: Record) -> str:
        """The code from the title of the amounts or from a column of its own; "" when nothing tells it."""
        text = record.text("currency")
        code = text.upper() if re.fullmatch(r"[A-Za-z]{3}", text) else ""
        if not code and text not in _NOTHING:
            self._note(record, "currency_invalid", "currency")
        if code and self.title_currency and code != self.title_currency:
            raise _WrongRow("currency_conflict", "currency")
        return code or self.title_currency

    def _count(self, record: Record, name: str) -> int | None:
        """A whole number. An empty cell is a zero: the report has the column and counted nothing."""
        if not self.table.has(name):
            return None
        if record.text(name) in _NOTHING:
            return 0
        number = parse_number(record.get(name))
        if number is None or not 0 <= number <= MAX_COUNT or number % 1:
            self._note(record, "number_invalid", name)
            return None
        return int(number)

    def _reported_leads(self, record: Record) -> int | None:
        """The column of leads, or else the results if they are leads: they may be clicks or messages too."""
        if self.table.has("leads"):
            return self._count(record, "leads")
        kind = normalize_text(record.text("result_type"))
        if kind and not _LEADS.search(kind):
            return None
        results = self._count(record, "results")
        # The type is empty where nothing was counted. Results of an empty type may be anything.
        is_unclear = results and not kind and self.table.has("result_type")
        return None if is_unclear else results

    def _note(self, record: Record, code: str, column: str) -> None:
        self.report.note(record.row, code, column, sheet=self.table.name)


def _with_all_campaigns(table: MappedTable) -> MappedTable:
    """The same rows, and also those of a campaign that is called "Umumiy" or "Total".

    `Table` leaves out rows that begin with such a word, because in other tables they are sums. Here a row
    with a day of its own is none, so a number is put in front of it, and it no longer begins with the word.
    """
    source = table.table
    day = next(header.index for header in source.headers if header.key == table.columns["day"])

    def shift(row: Row) -> Row:
        has_day = len(row) > day and row[day] is not None
        return (0 if has_day else None, *row) if row else row

    shifted = replace(
        source,
        sheet=replace(source.sheet, open_rows=lambda: map(shift, source.sheet.open_rows())),
        headers=tuple(replace(header, index=header.index + 1) for header in source.headers),
        header_rows=tuple(map(shift, source.header_rows)),
    )
    return MappedTable(shifted, table.columns)


def _currency_in_title(table: MappedTable) -> str:
    titles = {header.key: header.title for header in table.table.headers}
    found = _CURRENCY.search(titles[table.columns["spend"]])
    return found[1] if found else ""


def _may_be_periods(table: MappedTable) -> bool:
    """Is the chosen day perhaps only the first day of a row? A column called "Day" is above suspicion."""
    day = table.columns["day"]
    return not re.search(_DAY, day) and (table.has("last_day") or bool(re.search(_STARTS, day)))


def _is_day_first(table: MappedTable) -> bool:
    """Do dates with slashes begin with the day? "05/12/2026" does not tell, "25/12/2026" beside it does.

    Excel with American settings writes 12/5/2026 when it saves a CSV file, so the usual order is no proof.
    """
    cells = (record.get(field) for record in table.records() for field in ("day", "last_day"))
    dates = [found for cell in cells if isinstance(cell, str) and (found := _SLASHES.match(cell))]
    return any(int(found[1]) > 12 for found in dates) and all(int(found[2]) <= 12 for found in dates)


def _name(record: Record, field: str) -> str | None:
    text = " ".join(record.text(field).split())[:MAX_NAME]
    return None if text in _NOTHING else text


def _spend(record: Record) -> Decimal:
    """The amount of a row. An advert that was not shown has none; if it was shown, its price is missing."""
    if record.text("spend") in _NOTHING and all(record.text(name) in _NOTHING_OR_ZERO for name in _COUNTS):
        return Decimal(0)
    spend = parse_number(record.get("spend"))
    if spend is None or not 0 <= spend <= MAX_SPEND:
        raise _WrongRow("spend_invalid", "spend")
    return spend


# --- Levels -----------------------------------------------------------------------------------------------


def _most_detailed(ads: Mapping[_Ad, _Numbers]) -> dict[_Ad, _Numbers]:
    """Without rows that add up others: the line of a campaign above the lines of its ad sets."""
    levels: defaultdict[tuple[date, str], int] = defaultdict(int)
    for ad in ads:
        levels[ad.day, ad.campaign] = max(levels[ad.day, ad.campaign], ad.level)
    return {ad: numbers for ad, numbers in ads.items() if ad.level == levels[ad.day, ad.campaign]}


def _remove_other_levels(db: Session, ads: Iterable[_Ad]) -> int:
    """Delete what is stored for the same day and campaign at another level: it is the same money.

    Stored rows of the same level stay even if the file does not have them: it may contain only some adverts.
    """
    levels = {(ad.day, ad.campaign): ad.level for ad in ads}
    days = [day for day, _campaign in levels]
    query = select(AdSpend.id, AdSpend.day, AdSpend.campaign, AdSpend.ad_set, AdSpend.ad)
    outdated = []
    for row_id, *about in db.execute(query.where(AdSpend.day.between(min(days), max(days)))):
        stored = _Ad(*about)
        if levels.get((stored.day, stored.campaign), stored.level) != stored.level:
            outdated.append(row_id)
    for ids in chunked(outdated):
        statement = delete(AdSpend).where(AdSpend.id.in_(ids))
        db.execute(statement, execution_options={"synchronize_session": False})
    return len(outdated)


# --- Courses and totals -----------------------------------------------------------------------------------


def _courses_of(db: Session, ads: Iterable[_Ad]) -> dict[tuple[str, str | None], int | None]:
    """The course of every campaign and ad set, as far as their names tell.

    The dictionary of the lead cards ignores a course that stands next to other words, and the names of
    campaigns consist of such words: "Massaj_Toshkent_22-45". Hence an index of its own.
    """
    names = advert_index(db)
    return {place: only_course(names, *place) for place in {ad.place for ad in ads}}


def advert_index(db: Session) -> DictionaryIndex:
    courses = db.scalars(select(Course).order_by(Course.id)).all()
    return DictionaryIndex(entries(courses), noise=COURSE_NOISE | _FORMAT_WORDS)


def only_course(names: DictionaryIndex, campaign: str, ad_set: str | None) -> int | None:
    """The one course in the name of the campaign, or else of the ad set. How several share is not known."""
    for name in (campaign, ad_set):
        ids = names.find_all(name).ids
        if len(ids) == 1:
            return ids[0]
    return None


def _spend_by_currency(rows: Iterable[Values]) -> dict[str, str]:
    """For comparing with the total in Ads Manager."""
    totals: defaultdict[str, Decimal] = defaultdict(Decimal)
    for row in rows:
        totals[row["currency"]] += row["spend"]
    return {currency: str(total) for currency, total in sorted(totals.items())}
