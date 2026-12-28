"""Advertising reports: every amount is stored once, on its own day and in its own currency, or refused.

The traps come from real exports: rows with sums, further breakdowns, periods instead of days, the same days
at another level, results that are no leads. The names of the columns are listed in docs/IMPORT.md.
"""

from __future__ import annotations

import csv
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from sintetik.files import write_ads
from sintetik.world import WorldConfig, build_world
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.seed import ensure_defaults
from app.models import AdSpend, Course, ImportBatch
from app.models.enums import ImportKind, ImportStatus
from app.services.importers import ads
from app.services.importers.ads import AdsImporter
from app.services.importers.detect import detect
from app.services.importers.mapping import open_tables, suggest
from app.services.metrics.ads import campaigns
from app.services.metrics.filters import Filters
from tests.factories import make_course, make_lead, tashkent
from tests.importers.conftest import Imports
from tests.importers.helpers import Rows, csv_file, excel_time, save, workbook, xlsx

CAMPAIGN, AD_SET, AD = "Campaign name", "Ad set name", "Ad name"
DAY, SPENT = "Day", "Amount spent (USD)"
STARTS, ENDS = "Reporting starts", "Reporting ends"
BY_CAMPAIGN = (CAMPAIGN, DAY, SPENT)
BY_AD_SET = (CAMPAIGN, AD_SET, DAY, SPENT)
BY_AD = (CAMPAIGN, AD_SET, AD, DAY, SPENT)
MASSAJ, SMM = "Lid | Massaj", "Lid | SMM"
DEC_1, DEC_2 = date(2026, 12, 1), date(2026, 12, 2)
TODAY = date(2026, 12, 29)


@pytest.fixture(autouse=True)
def _clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ads, "local_today", lambda: TODAY)


def stored(db: Session, *fields: str) -> list[tuple[Any, ...]]:
    """The named columns of all rows in the order in which they were added."""
    db.expire_all()
    rows = db.scalars(select(AdSpend).order_by(AdSpend.id))
    return [tuple(getattr(row, field) for field in fields) for row in rows]


def total(db: Session) -> Decimal:
    return db.scalar(select(func.sum(AdSpend.spend))) or Decimal(0)


def counts(batch: ImportBatch) -> tuple[int, int, int, int]:
    """(new, updated, skipped, wrong) rows of a finished import."""
    assert batch.status == ImportStatus.DONE, (batch.summary, batch.errors)
    return batch.rows_new, batch.rows_updated, batch.rows_skipped, batch.rows_error


def problems(batch: ImportBatch) -> list[tuple[int, str, str]]:
    return [(error["row"], error["code"], error["column"]) for error in batch.errors]


# --- What is stored ---------------------------------------------------------------------------------------


def test_row_of_a_report(imports: Imports, db: Session) -> None:
    course = make_course(db, "Massaj")
    db.commit()
    header = (*BY_AD, "Impressions", "Link clicks", "Clicks (all)", "Leads", "Results", STARTS, ENDS)
    names = ("Lid | Massaj  | 2026-12", "Toshkent 22-45", "Video 1")
    numbers = ("1,234.565", "98,765", "432", "500", "21", "22")
    batch = imports.load(csv_file(header, (*names, "2026-12-01", *numbers, "2026-12-01", "2026-12-01")))
    [ad] = db.scalars(select(AdSpend))
    assert {column.name: getattr(ad, column.name) for column in AdSpend.__table__.columns} == {
        "id": ad.id,
        "row_key": ad.row_key,
        "day": DEC_1,
        "campaign": "Lid | Massaj | 2026-12",
        "ad_set": "Toshkent 22-45",
        "ad": "Video 1",
        "spend": Decimal("1234.57"),
        "currency": "USD",
        "impressions": 98765,
        "clicks": 432,
        "reported_leads": 21,
        "course_id": course.id,
        "import_batch_id": batch.id,
        "created_at": ad.created_at,
        "updated_at": ad.updated_at,
    }
    assert batch.summary == {
        "sheets": [""],
        "skipped_sheets": [],
        "first_day": "2026-12-01",
        "last_day": "2026-12-01",
        "spend": {"USD": "1234.57"},
        "sum_rows": 0,
        "merged_rows": 0,
        "replaced_rows": 0,
        "campaigns_without_course": [],
    }


def test_russian_report_saved_again_by_excel(imports: Imports, db: Session) -> None:
    """Semicolons, the old Windows encoding, decimal commas and dates with dots."""
    header = (
        "Название кампании", "Название группы объявлений", "Название объявления", "День",
        "Сумма затрат (USD)", "Показы", "Клики по ссылке", "Лиды",
    )  # fmt: skip
    row = ("Лиды | Массаж", "Ташкент", "Видео 1", "01.12.2026", "1\xa0234,56", "10\xa0500", "87", "9")
    imports.load(csv_file(header, row, delimiter=";", encoding="cp1251"))
    fields = ("day", "campaign", "ad_set", "ad", "spend", "currency", "impressions", "clicks")
    assert stored(db, *fields, "reported_leads") == [
        (DEC_1, "Лиды | Массаж", "Ташкент", "Видео 1", Decimal("1234.56"), "USD", 10500, 87, 9)
    ]


def test_columns_that_the_report_lacks_are_unknown_not_zero(imports: Imports, db: Session) -> None:
    imports.load(csv_file((CAMPAIGN, DAY, "Amount spent"), (MASSAJ, "2026-12-01", "12")))
    fields = ("ad_set", "ad", "currency", "impressions", "clicks", "reported_leads")
    assert stored(db, *fields) == [(None, None, "", None, None, None)]


def test_workbook_with_real_dates_and_numbers(imports: Imports, db: Session) -> None:
    header = (*BY_CAMPAIGN, "Impressions")
    imports.load(xlsx(header, (MASSAJ, excel_time(2026, 12, 1), 12.5, 1000.0), (MASSAJ, DEC_2, 3, 0)))
    assert stored(db, "day", "spend", "impressions") == [(DEC_1, 12.5, 1000), (DEC_2, 3, 0)]


def test_synthetic_report(imports: Imports, db: Session, tmp_path: Path) -> None:
    """The file of `make demo`: nothing is lost, every campaign finds its course, a second import is idle."""
    ensure_defaults(db)
    db.commit()
    config = WorldConfig(end=date(2026, 12, 22), days=40, leads=700, citizens=60, groups=2)
    path = write_ads(build_world(config), tmp_path / "reklama-sarfi.csv")
    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    spend = sum(Decimal(row[SPENT]) for row in rows)
    assert len(rows) > 200

    batch = imports.load(path.read_bytes())
    assert (counts(batch), batch.errors) == ((len(rows), 0, 0, 0), [])
    assert batch.summary["spend"] == {"USD": str(spend)}
    assert batch.summary["campaigns_without_course"] == []
    sums = select(func.sum(AdSpend.spend), func.sum(AdSpend.clicks), func.sum(AdSpend.reported_leads))
    assert db.execute(sums).one() == (
        spend,
        sum(int(row["Link clicks"]) for row in rows),
        sum(int(row["Results"]) for row in rows),
    )
    assert counts(imports.load(path.read_bytes())) == (0, 0, len(rows), 0)
    db.rollback()
    assert total(db) == spend


# --- Recognising the columns and the file -----------------------------------------------------------------

REPORT_HEADERS = {
    "Ads Reporting": {
        "campaign": CAMPAIGN,
        "ad_set": AD_SET,
        "ad": AD,
        "day": DAY,
        "result_type": "Result type",
        "results": "Results",
        "spend": SPENT,
        "impressions": "Impressions",
        "clicks": "Clicks (all)",
        "last_day": ENDS,
    },
    "table of campaigns": {
        "day": STARTS,
        "last_day": ENDS,
        "campaign": CAMPAIGN,
        "results": "Results",
        "result_type": "Result indicator",
        "spend": SPENT,
        "currency": "Currency",
        "impressions": "Impressions",
        "clicks": "Link clicks",
        "leads": "On-Facebook leads",
    },
    "Russian": {
        "campaign": "Название кампании",
        "ad_set": "Название группы объявлений",
        "ad": "Название объявления",
        "day": "День",
        "results": "Результаты",
        "result_type": "Индикатор результата",
        "spend": "Сумма затрат (USD)",
        "impressions": "Показы",
        "clicks": "Клики по ссылке",
        "leads": "Лиды",
        "last_day": "Дата окончания отчётности",
    },
    "Russian, older names": {
        "day": "Начало отчетного периода",
        "last_day": "Окончание отчетного периода",
        "campaign": "Кампания",
        "spend": "Потраченная сумма (RUB)",
        "clicks": "Клики (все)",
        "results": "Результат",
    },
    "made by hand": {
        "day": "Sana",
        "campaign": "Kampaniya",
        "ad_set": "E'lonlar guruhi",
        "ad": "E'lon",
        "spend": "Sarf (USD)",
        "currency": "Valyuta",
        "impressions": "Ko'rsatishlar",
        "clicks": "Bosishlar",
        "leads": "Lidlar soni",
    },
}
# Columns of the same reports that must not be mistaken for the wanted ones.
OTHER_COLUMNS = (
    "Campaign ID", "Campaign delivery", "Campaign budget", "Ad set ID", "Ad ID", "Account name", "Starts",
    "Ends", "Reach", "Frequency", "Unique link clicks", "CTR (link click-through rate)",
    "CPC (cost per link click) (USD)", "Cost per result", "Cost per lead (USD)", "Leads conversion rate",
    "Идентификатор кампании", "Статус показа", "Цена за результат", "Цена за лид (USD)", "Охват",
)  # fmt: skip


@pytest.mark.parametrize("columns", REPORT_HEADERS.values(), ids=REPORT_HEADERS.keys())
def test_columns_are_recognised(tmp_path: Path, columns: dict[str, str]) -> None:
    header = (*OTHER_COLUMNS[:12], *columns.values(), *OTHER_COLUMNS[12:])
    path = save(tmp_path, csv_file(header))
    assert detect(path) == ImportKind.ADS
    with open_tables(path, AdsImporter.fields) as source:
        found = suggest(source.headers().values(), source.samples(), AdsImporter.fields)
        titles = {key: header.title for key, header in source.headers().items()}
    assert {field: titles[key] for field, key in found.items()} == columns


@pytest.mark.parametrize(
    "rows",
    [
        pytest.param(
            [("№", "F.I.Sh.", "Telefon", "Tanlagan kursi"), (1, "Aliyev Vali", "00 111 11 11", "Massaj")],
            id="sheet",
        ),
        pytest.param(
            [
                ("Т/р", "Фуқаронинг Ф.И.Ш.", "Йўналиш", "Ҳолати", "Ваучер берилган сана"),
                (1, "Алиев Вали", "Массаж", "Ўқимоқда", "01.12.2026"),
            ],
            id="vouchers",
        ),
        pytest.param(
            [
                ("Т/р", "Гуруҳ рақами", "Ф.И.Ш.", "01.12.2026", "02.12.2026", "Жами соат"),
                (1, "MAS-01", "Алиев Вали", 4, 4, 8),
            ],
            id="lessons",
        ),
        pytest.param(
            [
                ("id", "created_time", "ad_name", "adset_name", "campaign_name", "full_name", "phone_number"),
                ("l:1", "2026-12-01T10:00:00+05:00", "Video 1", "22-45", MASSAJ, "Vali", "+998001111111"),
            ],
            id="answers of a lead form",
        ),
        pytest.param([("Sana", "Nima uchun", "Summa"), ("01.12.2026", "ijara", 100)], id="expenses"),
        pytest.param(
            [("Day", "Campaign", "Cost", "Clicks", "Impr."), ("2026-12-01", MASSAJ, 12.5, 31, 1000)],
            id="another advertising system",
        ),
    ],
)
def test_other_tables_are_not_taken_for_a_report(tmp_path: Path, rows: Rows) -> None:
    assert detect(save(tmp_path, xlsx(*rows))) != ImportKind.ADS


def test_report_in_a_language_that_is_not_known(imports: Imports, db: Session, tmp_path: Path) -> None:
    """The owner names the kind of the file and its columns once."""
    header = ("Kampagnenname", "Ausgegebener Betrag (EUR)", "Beginn", "Ende")
    first = csv_file(header, (MASSAJ, "5,50", "2026-12-01", "2026-12-01"))
    assert detect(save(tmp_path, first)) is None
    columns = {
        "campaign": "kampagnenname",
        "spend": "ausgegebener betrag eur",
        "day": "beginn",
        "last_day": "ende",
    }
    imports.run(imports.agree(imports.upload(first, kind=ImportKind.ADS).batch, columns=columns))
    second = imports.upload(csv_file(header, (MASSAJ, "7", "2026-12-02", "2026-12-02")), kind=ImportKind.ADS)
    assert counts(imports.run(second.batch)) == (1, 0, 0, 0)
    assert stored(db, "day", "spend", "currency") == [(DEC_1, 5.5, "EUR"), (DEC_2, 7, "EUR")]
    month = csv_file(header, (MASSAJ, "90", "2026-12-01", "2026-12-31"))
    refused = imports.run(imports.upload(month, kind=ImportKind.ADS).batch)
    assert refused.summary["code"] == "ads_not_daily"


# --- Sums inside the file ---------------------------------------------------------------------------------


@pytest.mark.parametrize("day", ["", "2026-12-01"])
def test_row_with_the_total_is_not_imported(imports: Imports, db: Session, day: str) -> None:
    """Ads Manager can add a row without names. It would double the spend of the whole report."""
    header = (*BY_AD, STARTS, ENDS)
    row = (MASSAJ, "22-45", "Video 1", "2026-12-01", "10.00", "2026-12-01", "2026-12-01")
    batch = imports.load(
        csv_file(
            header,
            ("", "", "", day, "14.00", "2026-12-01", "2026-12-31"),
            row,
            (MASSAJ, "22-45", "Video 2", "2026-12-02", "4.00", "2026-12-02", "2026-12-02"),
            ("—", "—", "—", day, "14.00", "", ""),
        )
    )
    assert (counts(batch), batch.errors) == ((2, 0, 2, 0), [])
    assert (batch.summary["sum_rows"], batch.summary["spend"]) == (2, {"USD": "14.00"})
    assert total(db) == 14


def test_file_with_nothing_but_the_total(imports: Imports) -> None:
    failed = imports.load(csv_file(BY_CAMPAIGN, ("", "", "14.00")))
    assert (failed.status, failed.summary["code"]) == (ImportStatus.FAILED, "no_rows")


def test_names_in_merged_cells_are_not_lost_without_a_word(imports: Imports, db: Session) -> None:
    """The formatted export names a campaign only once. Below it stand no sums but days of the same campaign,
    and with a daily budget their amounts are even equal to what has been read so far."""
    rows = [(MASSAJ, "2026-12-01", 10), (None, "2026-12-02", 10), (None, "2026-12-03", 10)]
    batch = imports.load(xlsx(BY_CAMPAIGN, *rows, (SMM, "2026-12-01", 5), (None, "2026-12-02", 6)))
    assert (counts(batch), batch.summary["sum_rows"]) == ((2, 0, 0, 3), 0)
    assert problems(batch) == [(row, "campaign_missing", "campaign") for row in (3, 4, 6)]
    assert batch.summary["spend"] == {"USD": "15.00"}
    single = imports.load(xlsx(BY_CAMPAIGN, *rows))
    assert (counts(single), problems(single)[0]) == ((0, 0, 1, 2), (3, "campaign_missing", "campaign"))


def test_total_of_every_day(imports: Imports, db: Session) -> None:
    """Days first, campaigns below: the line of a day names no campaign, but adds the others up."""
    batch = imports.load(
        csv_file(
            BY_CAMPAIGN,
            ("", "2026-12-01", "15.01"),  # each amount below was rounded
            (MASSAJ, "2026-12-01", "10.00"),
            (SMM, "2026-12-01", "5.00"),
            ("", "2026-12-02", "7.00"),
            (MASSAJ, "2026-12-02", "7.00"),
            ("", "2026-12-03", ""),
        )
    )
    assert (counts(batch), batch.errors, batch.summary["sum_rows"]) == ((3, 0, 3, 0), [], 3)
    assert total(db) == 22


@pytest.mark.parametrize("name", ["Umumiy", "Umumiy 2026", "Total", "Итого"])
def test_campaign_may_be_called_like_a_total(imports: Imports, db: Session, name: str) -> None:
    """A row that begins with such a word is left out only if it has no day, as in every other table."""
    rows = [(name, "2026-12-01", "10"), (MASSAJ, "2026-12-01", "5"), (name, "", "15")]
    batch = imports.load(csv_file(BY_CAMPAIGN, *rows))
    assert (counts(batch), batch.errors) == ((2, 0, 0, 0), [])
    assert stored(db, "campaign", "spend") == [(name, 10), (MASSAJ, 5)]


def test_repeated_header_and_empty_rows_are_left_out(imports: Imports, db: Session) -> None:
    rows = (BY_CAMPAIGN, (MASSAJ, "2026-12-01", 10), (), BY_CAMPAIGN, (SMM, "2026-12-01", None))
    batch = imports.load(xlsx(*rows, (SMM, "x", 1)))
    assert (counts(batch), problems(batch)) == ((2, 0, 0, 1), [(6, "day_invalid", "day")])


def test_line_of_a_campaign_above_its_ad_sets_is_a_sum(imports: Imports, db: Session) -> None:
    batch = imports.load(
        csv_file(
            BY_AD_SET,
            (MASSAJ, "", "2026-12-01", "10.00"),
            (MASSAJ, "22-45", "2026-12-01", "6.00"),
            (MASSAJ, "Yaqin", "2026-12-01", "4.00"),
            (SMM, "", "2026-12-01", "3.00"),  # nothing below it, so this is all that is known
        )
    )
    assert (counts(batch), batch.summary["sum_rows"]) == ((3, 0, 1, 0), 1)
    assert stored(db, "campaign", "ad_set", "spend") == [
        (MASSAJ, "22-45", 6),
        (MASSAJ, "Yaqin", 4),
        (SMM, None, 3),
    ]


def test_line_is_a_sum_only_of_what_stands_below_it(imports: Imports, db: Session) -> None:
    """One ad set has its adverts below, of the other only its own line is known."""
    batch = imports.load(
        csv_file(
            BY_AD,
            (MASSAJ, "", "", "2026-12-01", "10.00"),
            (MASSAJ, "22-45", "", "2026-12-01", "7.00"),
            (MASSAJ, "22-45", "Video 1", "2026-12-01", "3.00"),
            (MASSAJ, "22-45", "Video 2", "2026-12-01", "4.00"),
            (MASSAJ, "Yaqin", "", "2026-12-01", "3.00"),
        )
    )
    assert (counts(batch), batch.summary["sum_rows"]) == ((3, 0, 2, 0), 2)
    assert stored(db, "ad_set", "ad", "spend") == [
        ("22-45", "Video 1", 3),
        ("22-45", "Video 2", 4),
        ("Yaqin", None, 3),
    ]


def test_same_report_on_two_sheets_counts_once(imports: Imports, db: Session) -> None:
    row = (MASSAJ, "22-45", "2026-12-01", 6)
    batch = imports.load(
        workbook(
            {
                "Formatted": [BY_AD_SET, row],
                "Raw": [BY_AD_SET, row, (MASSAJ, "Yaqin", "2026-12-01", 4)],
                "Campaigns": [BY_CAMPAIGN, (MASSAJ, "2026-12-01", 10)],
                "Izoh": [("Kim", "Nima"), ("Aliyev Vali", "tekshirdi")],
            }
        )
    )
    assert counts(batch) == (2, 0, 2, 0)
    assert (batch.summary["sum_rows"], batch.summary["merged_rows"]) == (1, 1)
    assert batch.summary["sheets"] == ["Formatted", "Raw", "Campaigns"]
    assert batch.summary["skipped_sheets"] == ["Izoh"]
    assert total(db) == 10


# --- Further breakdowns -----------------------------------------------------------------------------------


def test_parts_of_one_advert_are_added_up(imports: Imports, db: Session) -> None:
    """A breakdown by age gives one advert several rows for the same day, even with equal numbers."""
    content = csv_file(
        (*BY_AD, "Age", "Impressions", "Link clicks", "Leads"),
        (MASSAJ, "22-45", "Video 1", "2026-12-01", "1.255", "18-24", "100", "5", ""),
        (MASSAJ, "22-45", "Video 1", "2026-12-01", "2.25", "25-34", "300", "9", "2"),
        (MASSAJ, "22-45", "Video 1", "2026-12-01", "2.25", "35-44", "300", "9", "2"),
        (MASSAJ, "22-45", "Video 2", "2026-12-01", "1.00", "18-24", "70", "1", "1"),
    )
    batch = imports.load(content)
    assert (counts(batch), batch.summary["merged_rows"]) == ((2, 0, 2, 0), 2)
    assert stored(db, "ad", "spend", "impressions", "clicks", "reported_leads") == [
        ("Video 1", Decimal("5.76"), 700, 23, 4),  # 5.755: rounded once, after adding
        ("Video 2", 1, 70, 1, 1),
    ]
    assert counts(imports.load(content)) == (0, 0, 4, 0)
    assert total(db) == Decimal("6.76")


def test_sum_with_an_unknown_part_is_unknown(imports: Imports, db: Session) -> None:
    batch = imports.load(
        csv_file(
            (*BY_CAMPAIGN, "Impressions", "Link clicks"),
            (MASSAJ, "2026-12-01", "1", "100", "5"),
            (MASSAJ, "2026-12-01", "2", "?", "9"),
        )
    )
    assert problems(batch) == [(3, "number_invalid", "impressions")]
    assert stored(db, "spend", "impressions", "clicks") == [(3, None, 14)]


# --- The same days again ----------------------------------------------------------------------------------


def test_corrected_numbers_replace_the_old_ones(imports: Imports, db: Session) -> None:
    """Meta corrects past days; adverts that the new file does not mention stay as they are."""
    first = imports.load(
        csv_file(
            BY_AD,
            (MASSAJ, "22-45", "Video 1", "2026-12-01", "6.00"),
            (MASSAJ, "22-45", "Video 2", "2026-12-01", "4.00"),
            (MASSAJ, "Yaqin", "Video 1", "2026-12-01", "3.00"),
        )
    )
    second = imports.load(
        csv_file(
            BY_AD,
            (MASSAJ, "22-45", "Video 1", "2026-12-01", "6.40"),
            (MASSAJ, "22-45", "Video 1", "2026-12-02", "1.00"),
            (MASSAJ, "Yaqin", "Video 1", "2026-12-01", "3.00"),
        )
    )
    assert (counts(second), second.summary["replaced_rows"]) == ((1, 1, 1, 0), 0)
    assert stored(db, "day", "ad_set", "ad", "spend", "import_batch_id") == [
        (DEC_1, "22-45", "Video 1", Decimal("6.40"), second.id),
        (DEC_1, "22-45", "Video 2", 4, first.id),
        (DEC_1, "Yaqin", "Video 1", 3, first.id),
        (DEC_2, "22-45", "Video 1", 1, second.id),
    ]


CAMPAIGN_LEVEL = csv_file(
    BY_CAMPAIGN,
    (MASSAJ, "2026-12-01", "10.00"),
    (MASSAJ, "2026-12-02", "20.00"),
    (SMM, "2026-12-01", "5.00"),
)
AD_SET_LEVEL = csv_file(
    BY_AD_SET, (MASSAJ, "22-45", "2026-12-01", "7.00"), (MASSAJ, "Yaqin", "2026-12-01", "3.10")
)
AD_LEVEL = csv_file(
    BY_AD,
    (MASSAJ, "22-45", "Video 1", "2026-12-01", "3.00"),
    (MASSAJ, "22-45", "Video 2", "2026-12-01", "4.00"),
    (MASSAJ, "Yaqin", "Video 1", "2026-12-01", "3.20"),
)
AD_LEVEL_WITHOUT_SETS = csv_file(
    (CAMPAIGN, AD, DAY, SPENT),
    (MASSAJ, "Video 1", "2026-12-01", "6.30"),  # in both ad sets together
    (MASSAJ, "Video 2", "2026-12-01", "4.00"),
)


@pytest.mark.parametrize(
    ("newer", "replaced", "spend"),
    [
        pytest.param(AD_SET_LEVEL, 1, "35.10", id="by ad set"),
        pytest.param(AD_LEVEL, 1, "35.20", id="by advert"),
        pytest.param(AD_LEVEL_WITHOUT_SETS, 1, "35.30", id="by advert without ad sets"),
    ],
)
def test_more_detailed_report_replaces_the_campaign(
    imports: Imports, db: Session, newer: bytes, replaced: int, spend: str
) -> None:
    """Only for the days and campaigns that it contains: 10.00 goes, 20.00 and 5.00 stay."""
    imports.load(CAMPAIGN_LEVEL)
    batch = imports.load(newer)
    assert batch.summary["replaced_rows"] == replaced
    assert total(db) == Decimal(spend)
    assert stored(db, "day", "campaign", "spend")[:2] == [(DEC_2, MASSAJ, 20), (DEC_1, SMM, 5)]
    assert imports.load(newer).summary["replaced_rows"] == 0


@pytest.mark.parametrize(
    ("older", "newer", "replaced", "spend"),
    [
        pytest.param(AD_LEVEL, AD_SET_LEVEL, 3, "10.10", id="adverts by ad sets"),
        pytest.param(AD_LEVEL, AD_LEVEL_WITHOUT_SETS, 3, "10.30", id="adverts by adverts without sets"),
        pytest.param(AD_SET_LEVEL, CAMPAIGN_LEVEL, 2, "35.00", id="ad sets by the campaign"),
    ],
)
def test_newer_report_wins_even_if_it_is_less_detailed(
    imports: Imports, db: Session, older: bytes, newer: bytes, replaced: int, spend: str
) -> None:
    imports.load(older)
    assert imports.load(newer).summary["replaced_rows"] == replaced
    assert total(db) == Decimal(spend)


def test_adverts_of_one_ad_set_do_not_replace_the_other(imports: Imports, db: Session) -> None:
    imports.load(AD_SET_LEVEL)
    newer = csv_file(BY_AD, (MASSAJ, "22-45", "Video 1", "2026-12-01", "7.10"))
    assert imports.load(newer).summary["replaced_rows"] == 1
    assert stored(db, "ad_set", "ad", "spend") == [
        ("Yaqin", None, Decimal("3.10")),
        ("22-45", "Video 1", Decimal("7.10")),
    ]


def test_report_with_fewer_columns_takes_nothing_away(imports: Imports, db: Session) -> None:
    """What it does not tell stays known; what it tells is news, also when results turn out to be no leads."""
    header = (*BY_CAMPAIGN, "Impressions", "Link clicks", "Results")
    imports.load(csv_file(header, (MASSAJ, "2026-12-01", "10", "1000", "50", "4")))
    fields = ("spend", "currency", "impressions", "clicks", "reported_leads")
    imports.load(csv_file((CAMPAIGN, DAY, "Amount spent"), (MASSAJ, "2026-12-01", "10.40")))
    assert stored(db, *fields) == [(Decimal("10.40"), "USD", 1000, 50, 4)]
    header = (*BY_CAMPAIGN, "Link clicks", "Results", "Result type")
    imports.load(csv_file(header, (MASSAJ, "2026-12-01", "10.40", "", "50", "Link clicks")))
    assert stored(db, *fields) == [(Decimal("10.40"), "USD", 1000, 0, None)]


# --- Other names ------------------------------------------------------------------------------------------

COUNTED = (*BY_AD, "Impressions", "Link clicks")


def report(campaign: str, ad_set: str, *amounts: tuple[str, str, str], first: int = 1) -> bytes:
    """One advert, a row for every day of December from `first` on: amount, impressions, clicks."""
    days = [f"2026-12-{first + number:02d}" for number in range(len(amounts))]
    rows = zip(days, amounts, strict=True)
    return csv_file(COUNTED, *[(campaign, ad_set, "Video 1", day, *numbers) for day, numbers in rows])


THREE_DAYS = (("10.55", "1003", "31"), ("11.20", "1107", "28"), ("8.02", "760", "19"))
# A week later: Meta has corrected the last of these days, and there is a fourth one.
CORRECTED = (*THREE_DAYS[:2], ("8.10", "771", "19"), ("9.00", "900", "22"))


@pytest.mark.parametrize("names", [("Lid | Massaj yangi", "22-45"), (MASSAJ, "Toshkent 22-45")])
def test_new_name_does_not_double_the_spend(imports: Imports, db: Session, names: tuple[str, str]) -> None:
    """Ads Manager exports past days with the names of today."""
    imports.load(report(MASSAJ, "22-45", *THREE_DAYS))
    batch = imports.load(report(*names, *CORRECTED))
    assert (counts(batch), batch.summary["replaced_rows"]) == ((4, 0, 0, 0), 3)
    assert set(stored(db, "campaign", "ad_set")) == {names}
    assert total(db) == Decimal("38.85")
    assert imports.load(report(*names, *CORRECTED)).summary["replaced_rows"] == 0


def test_days_before_the_report_keep_the_former_name(imports: Imports, db: Session) -> None:
    imports.load(report(MASSAJ, "22-45", *THREE_DAYS))
    imports.load(report("Yangi nom", "22-45", *CORRECTED[1:], first=2))
    assert [row[1] for row in sorted(stored(db, "day", "campaign"))] == [MASSAJ, *["Yangi nom"] * 3]
    assert total(db) == Decimal("38.85")


@pytest.mark.parametrize(
    ("other", "is_known"),
    [
        # Two adverts with the same daily budget that is always used up.
        ((("10.55", "2050", "64"), ("11.20", "1980", "70"), ("8.02", "1500", "33")), False),
        ((("10.55", "", ""), ("11.20", "", ""), ("8.02", "", "")), False),
        (THREE_DAYS, True),  # it was there before under its own name
    ],
)
def test_other_advert_is_not_taken_for_a_renamed_one(
    imports: Imports, db: Session, other: tuple[tuple[str, str, str], ...], is_known: bool
) -> None:
    """The second report has only this one, so nothing else speaks for the first."""
    imports.load(report(MASSAJ, "22-45", *THREE_DAYS))
    if is_known:
        imports.load(report(SMM, "22-45", *[("1.00", "90", "2")] * 3))
    assert imports.load(report(SMM, "22-45", *other)).summary["replaced_rows"] == 0
    assert total(db) == 2 * Decimal("29.77")


def test_equal_amounts_alone_prove_nothing(imports: Imports, db: Session) -> None:
    for name in (MASSAJ, SMM):
        rows = [(name, f"2026-12-{day:02d}", "10.00") for day in range(1, 8)]
        assert imports.load(csv_file(BY_CAMPAIGN, *rows)).summary["replaced_rows"] == 0
    assert total(db) == 140


# --- Days -------------------------------------------------------------------------------------------------


def test_amount_for_a_whole_period_is_refused(imports: Imports, db: Session) -> None:
    """The export has no daily breakdown. Which day the money belongs to can only be asked in Ads Manager."""
    header = (STARTS, ENDS, CAMPAIGN, SPENT)
    rows = [("2026-12-01", "2026-12-21", name, "100.00") for name in (MASSAJ, SMM)]
    failed = imports.load(csv_file(header, *rows, ("2026-12-01", "2026-12-21", "", "200.00")))
    assert failed.status == ImportStatus.FAILED
    params = {"first": "2026-12-01", "last": "2026-12-21"}
    assert failed.summary == {"code": "ads_not_daily", "params": params}
    assert problems(failed) == [(2, "row_not_daily", "day"), (3, "row_not_daily", "day")]
    assert stored(db, "id") == []


def test_period_of_one_day_is_that_day(imports: Imports, db: Session) -> None:
    header = (STARTS, ENDS, CAMPAIGN, SPENT)
    rows = [(day, day, MASSAJ, "4") for day in ("2026-12-01", "2026-12-02")]
    assert counts(imports.load(csv_file(header, *rows))) == (2, 0, 0, 0)
    assert stored(db, "day") == [(DEC_1,), (DEC_2,)]


def test_column_with_the_day_decides(imports: Imports, db: Session) -> None:
    """Beside it "Reporting starts" and "Reporting ends" may also tell the period of the whole report."""
    row = (MASSAJ, "2026-12-02", "4", "2026-12-01", "2026-12-31")
    imports.load(csv_file((*BY_CAMPAIGN, STARTS, ENDS), row))
    assert stored(db, "day") == [(DEC_2,)]


def test_one_long_period_among_days_is_a_wrong_row(imports: Imports, db: Session) -> None:
    header = (STARTS, ENDS, CAMPAIGN, SPENT)
    days = [("2026-12-01", "2026-12-01"), ("2026-12-02", "2026-12-08"), ("2026-12-02", "")]
    batch = imports.load(csv_file(header, *[(*day, MASSAJ, "4") for day in days]))
    assert counts(batch) == (1, 0, 0, 2)
    assert problems(batch) == [(3, "row_not_daily", "day"), (4, "row_not_daily", "day")]


def test_start_of_a_period_is_no_day_when_its_end_is_left_out(imports: Imports) -> None:
    """Whether the owner takes the end out of the wizard or out of the file."""
    header, row = (STARTS, ENDS, CAMPAIGN, SPENT), ("2026-12-01", "2026-12-21", MASSAJ, "100.00")
    columns = {"day": "reporting starts", "campaign": "campaign name", "spend": "amount spent usd"}
    for failed in (
        imports.load(csv_file(header, row), columns=columns),
        imports.load(csv_file((STARTS, CAMPAIGN, SPENT), (row[0], *row[2:]))),
    ):
        assert failed.summary == {"code": "ads_not_daily", "params": {"first": "2026-12-01", "last": None}}


def test_weeks_are_no_days(imports: Imports) -> None:
    """The owner chose the column "Week" by hand."""
    content = csv_file((CAMPAIGN, "Week", SPENT), (MASSAJ, "2026-12-07 - 2026-12-13", "70"))
    batch = imports.upload(content, kind=ImportKind.ADS).batch
    columns = {"campaign": "campaign name", "day": "week", "spend": "amount spent usd"}
    failed = imports.run(imports.agree(batch, columns=columns))
    assert failed.summary["params"] == {"first": "2026-12-07", "last": "2026-12-13"}


@pytest.mark.parametrize(
    "period",
    [
        "2026-12-01 - 2026-12-07",
        "2026-12-01—2026-12-07",
        "01.12.2026 – 07.12.2026",
        "2026-12-01 to 2026-12-07",
    ],
)
def test_period_in_one_cell(imports: Imports, period: str) -> None:
    """The page explains how to export days, whatever stands between the two dates."""
    failed = imports.load(csv_file(BY_CAMPAIGN, (MASSAJ, period, "70")))
    params = {"first": "2026-12-01", "last": "2026-12-07"}
    assert failed.summary == {"code": "ads_not_daily", "params": params}


GOOD = (SMM, "2026-11-30", "1.00")


@pytest.mark.parametrize(
    ("typed", "day"),
    [
        ("2026-12-01", DEC_1),
        ("01.12.2026", DEC_1),
        ("1.12.2026", DEC_1),
        ("2026-12-01 00:00:00", DEC_1),
        ("Dec 1, 2026", DEC_1),
        ("Tue, Dec 1, 2026", DEC_1),
        ("1 дек. 2026 г.", DEC_1),
        ("2026-12-01T00:00:00+05:00", DEC_1),
        ("46357", DEC_1),  # how Excel counts days
        ("12/25/2026", None),
        ("12/05/2026", None),  # 12 May or 5 December: a report never tells
        ("31.11.2026", None),
        ("dekabr", None),
        ("", None),
        # Several days in one cell: the amount belongs to none of them.
        ("2026-12-01-2026-12-07", None),
        ("01.12.2026-07.12.2026", None),
        ("Dec 1-7, 2026", None),
        ("1–7 декабря 2026 г.", None),
        # No advert ran on these days.
        ("2062-12-01", None),
        ("2026-12-31", None),
        ("1999-12-01", None),
    ],
)
def test_spellings_of_a_day(imports: Imports, db: Session, typed: str, day: date | None) -> None:
    batch = imports.load(csv_file(BY_CAMPAIGN, GOOD, (MASSAJ, typed, "2.00")))
    assert stored(db, "day")[1:] == ([(day,)] if day else [])
    assert problems(batch) == ([] if day else [(3, "day_invalid", "day")])


def test_american_dates_are_not_read_as_other_days(imports: Imports, db: Session) -> None:
    """Read in the usual order, 12/1/2026 would become the 12th of January without anybody noticing."""
    rows = [(MASSAJ, f"12/{day}/2026", "2.00") for day in (1, 2, 12, 13, 22)]
    failed = imports.load(csv_file(BY_CAMPAIGN, *rows))
    assert (failed.status, failed.summary["code"]) == (ImportStatus.FAILED, "all_rows_failed")
    assert {code for _row, code, _column in problems(failed)} == {"day_invalid"}
    assert stored(db, "id") == []


def test_slashes_are_read_when_the_column_proves_their_order(imports: Imports, db: Session) -> None:
    rows = [(MASSAJ, day, "2.00") for day in ("01/12/2026", "02/12/2026", "13/12/2026")]
    imports.load(csv_file(BY_CAMPAIGN, *rows))
    assert stored(db, "day") == [(DEC_1,), (DEC_2,), (date(2026, 12, 13),)]


def test_column_with_both_orders_proves_nothing(imports: Imports, db: Session) -> None:
    rows = [(MASSAJ, day, "2.00") for day in ("13/12/2026", "12/14/2026", "01/12/2026")]
    batch = imports.load(csv_file(BY_CAMPAIGN, GOOD, *rows))
    assert counts(batch) == (1, 0, 0, 3)
    assert stored(db, "day") == [(date(2026, 11, 30),)]


# --- Amounts and currencies -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("typed", "spend"),
    [
        ("1234.56", "1234.56"),
        ("1,234.56", "1234.56"),
        ("1 234,56", "1234.56"),
        ("1 234,56", "1234.56"),
        ("1.234,56", "1234.56"),
        ("$12.50", "12.50"),
        ("0.005", "0.01"),
        ("0", "0"),
        ("", "0"),  # the advert was not shown
        ("—", "0"),
        ("-5.00", None),
        ("1,2,3", None),
        ("bepul", None),
        ("120211111111111111", None),  # an ID: PostgreSQL has no room for it
    ],
)
def test_spellings_of_an_amount(imports: Imports, db: Session, typed: str, spend: str | None) -> None:
    header = (*BY_CAMPAIGN, "Impressions")
    batch = imports.load(csv_file(header, (*GOOD, "5"), (MASSAJ, "2026-12-01", typed, "")))
    assert stored(db, "spend")[1:] == ([(Decimal(spend),)] if spend else [])
    assert problems(batch) == ([] if spend else [(3, "spend_invalid", "spend")])


def test_advert_that_was_shown_has_a_price(imports: Imports, db: Session) -> None:
    """An empty amount beside a thousand impressions is not zero, it is lost."""
    header = (*BY_CAMPAIGN, "Impressions", "Leads")
    rows = [("2026-12-01", "", "1000", ""), ("2026-12-02", "—", "", "2"), ("2026-12-03", "", "0", "")]
    batch = imports.load(csv_file(header, (*GOOD, "5", "1"), *[(MASSAJ, *row) for row in rows]))
    assert problems(batch) == [(3, "spend_invalid", "spend"), (4, "spend_invalid", "spend")]
    assert stored(db, "day", "spend")[1:] == [(date(2026, 12, 3), 0)]


@pytest.mark.parametrize(
    ("typed", "number"),
    [
        ("1,000", 1000),
        ("1 000", 1000),
        ("0", 0),
        ("", 0),  # the report has the column, so it counted nothing
        ("—", 0),
        ("-3", None),
        ("12.5", None),
        ("ko'p", None),
        ("120211111111111111", None),
        ("1e300", None),
    ],
)
def test_spellings_of_a_count(imports: Imports, db: Session, typed: str, number: int | None) -> None:
    """A number that is not clear does not stop the row: its amount is still right."""
    header = (*BY_CAMPAIGN, "Impressions")
    batch = imports.load(csv_file(header, (*GOOD, "5"), (MASSAJ, "2026-12-01", "2.00", typed)))
    assert stored(db, "spend", "impressions")[1:] == [(2, number)]
    assert problems(batch) == ([] if number is not None else [(3, "number_invalid", "impressions")])


def test_number_beyond_every_limit(imports: Imports, db: Session) -> None:
    imports.load(xlsx((*BY_CAMPAIGN, "Impressions"), (MASSAJ, "2026-12-01", 1, 1e300)))
    assert stored(db, "impressions") == [(None,)]


@pytest.mark.parametrize(
    ("title", "cell", "currency", "wrong"),
    [
        ("Amount spent (USD)", None, "USD", []),
        ("Сумма затрат (UZS)", None, "UZS", []),
        ("Amount spent", None, "", []),
        ("Amount spent", "usd", "USD", []),
        ("Amount spent (USD)", "", "USD", []),
        ("Amount spent (USD)", "USD", "USD", []),
        ("Amount spent", "dollar", "", [(2, "currency_invalid", "currency")]),
        ("Sarf ($)", None, "USD", []),
        ("Sarf, usd", None, "USD", []),
        ("Sarf (so'm)", None, "UZS", []),
        ("Sarf (руб.)", None, "RUB", []),
        ("Sarf (USD yoki so'm)", None, "", []),
    ],
)
def test_currency_from_the_title_or_a_column(
    imports: Imports, db: Session, title: str, cell: str | None, currency: str, wrong: list[Any]
) -> None:
    header, row = [CAMPAIGN, DAY, title], [MASSAJ, "2026-12-01", "12.00"]
    if cell is not None:
        header.append("Currency")
        row.append(cell)
    batch = imports.load(csv_file(header, row))
    assert stored(db, "currency") == [(currency,)]
    assert problems(batch) == wrong


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        ("$12.50", (Decimal("12.50"), "USD")),
        ("12,50 USD", (Decimal("12.50"), "USD")),
        ("150 000 so'm", (Decimal(150_000), "UZS")),
        ("€3", (Decimal(3), "EUR")),
        ("12.50", (Decimal("12.50"), "")),
    ],
)
def test_currency_beside_the_amount(
    imports: Imports, db: Session, amount: str, expected: tuple[Any, ...]
) -> None:
    imports.load(csv_file((CAMPAIGN, DAY, "Amount spent"), (MASSAJ, "2026-12-01", amount)))
    assert stored(db, "spend", "currency") == [expected]


def test_amounts_in_two_currencies_are_never_added_up(imports: Imports, db: Session) -> None:
    header = (CAMPAIGN, DAY, "Amount spent", "Currency")
    batch = imports.load(
        csv_file(
            header,
            (MASSAJ, "2026-12-01", "10", "USD"),
            (SMM, "2026-12-01", "50000", "UZS"),
            (MASSAJ, "2026-12-01", "90000", "UZS"),  # the same campaign on the same day
            (MASSAJ, "2026-12-02", "2.5", "USD"),
        )
    )
    assert problems(batch) == [(4, "currency_conflict", "currency")]
    assert batch.summary["spend"] == {"USD": "12.50", "UZS": "50000.00"}


def test_title_and_column_name_different_currencies(imports: Imports, db: Session) -> None:
    rows = [(MASSAJ, "2026-12-01", "10", "UZS"), (SMM, "2026-12-01", "4", "USD")]
    batch = imports.load(csv_file((*BY_CAMPAIGN, "Currency"), *rows))
    assert problems(batch) == [(2, "currency_conflict", "currency")]
    assert stored(db, "campaign", "currency") == [(SMM, "USD")]


# --- Results that are leads, and others -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("title", "kind", "results", "leads"),
    [
        ("Result type", "Leads (form)", "3", 3),
        ("Result type", "On-Facebook leads", "3", 3),
        ("Result indicator", "actions:onsite_conversion.lead_grouped", "3", 3),
        ("Result indicator", "actions:offsite_conversion.fb_pixel_lead", "3", 3),
        ("Тип результата", "Лиды (форма)", "3", 3),
        ("Result type", "Link clicks", "57", None),
        ("Result indicator", "actions:onsite_conversion.messaging_conversation_started_7d", "57", None),
        ("Result indicator", "reach", "8000", None),
        ("Result type", "Multiple conversions", "Multiple conversions", None),
        ("Result type", "", "", 0),  # nothing happened, so there is nothing to name
        ("Result type", "", "5", None),
    ],
)
def test_results_count_only_if_they_are_leads(
    imports: Imports, db: Session, title: str, kind: str, results: str, leads: int | None
) -> None:
    batch = imports.load(
        csv_file((*BY_CAMPAIGN, "Results", title), (MASSAJ, "2026-12-01", "9", results, kind))
    )
    assert (stored(db, "reported_leads"), batch.errors) == ([(leads,)], [])


def test_results_without_a_type_are_taken_for_leads(imports: Imports, db: Session) -> None:
    imports.load(csv_file((*BY_CAMPAIGN, "Results"), (MASSAJ, "2026-12-01", "9", "3")))
    assert stored(db, "reported_leads") == [(3,)]


def test_column_of_leads_is_better_than_results(imports: Imports, db: Session) -> None:
    header = (*BY_CAMPAIGN, "Results", "Result type", "Leads")
    row = (MASSAJ, "2026-12-01", "9", "57", "Link clicks", "2")
    imports.load(csv_file(header, row, (MASSAJ, "2026-12-02", "9", "40", "Link clicks", "")))
    assert stored(db, "reported_leads") == [(2,), (0,)]


def test_page_of_adverts_understands_what_was_stored(imports: Imports, db: Session) -> None:
    """A day without leads is a zero, but clicks are no leads: that campaign has no price of a lead."""
    for day in ("2026-12-01", "2026-12-02"):  # the page shows only days whose leads are known
        make_lead(db, received_at=tashkent(day))
    db.commit()
    header = (*BY_CAMPAIGN, "Results", "Result type")
    batch = imports.load(
        csv_file(
            header,
            (MASSAJ, "2026-12-01", "6.00", "3", "Leads (form)"),
            (MASSAJ, "2026-12-02", "4.00", "", ""),
            (SMM, "2026-12-01", "5.00", "40", "Link clicks"),
            (SMM, "2026-12-02", "1.00", "", ""),
        )
    )
    assert counts(batch) == (4, 0, 0, 0)
    rows = campaigns(db, Filters(DEC_1, DEC_2))
    assert [(row.campaign, row.spend, row.reported_leads, row.per_reported_lead) for row in rows] == [
        (MASSAJ, Decimal(10), 3, Decimal(10) / 3),
        (SMM, Decimal(6), None, None),
    ]


# --- Courses ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("campaign", "ad_set", "course"),
    [
        ("Lid | Massaj | 2026-12", "22-45", "massaj"),
        ("MASSAJ_22-45_TOSHKENT", "", "massaj"),
        ("Лиды - Массаж - Ташкент", "", "massaj"),
        ("Lid | Mobilografiya", "", "videomontaj"),
        ("Massaj | video 2", "", "massaj"),  # the form of the advert, not the course of video editing
        ("Lidlar dekabr", "Vizaj ayollar", "vizaj"),
        ("Massaj va Vizaj", "Vizaj ayollar", "vizaj"),
        ("SMM kursi", "Vizajist ayollar", "smm"),  # an advert of SMM for women who do make-up
        ("Massaj va Vizaj | dekabr", "22-45", None),
        ("Lidlar - video", "Toshkent", None),
        ("Yangi lidlar", "", None),
    ],
)
def test_course_of_a_campaign(
    imports: Imports, db: Session, campaign: str, ad_set: str, course: str | None
) -> None:
    ensure_defaults(db)
    db.commit()
    batch = imports.load(csv_file(BY_AD_SET, (campaign, ad_set, "2026-12-01", "9")))
    code = select(Course.code).join(AdSpend, AdSpend.course_id == Course.id)
    assert db.scalar(code) == course
    assert batch.summary["campaigns_without_course"] == ([] if course else [campaign])


def test_list_of_campaigns_without_a_course_is_short(imports: Imports) -> None:
    rows = [(f"Umumiy {number:02d}", "2026-12-01", "1") for number in range(60, 0, -1)]
    listed = imports.load(csv_file(BY_CAMPAIGN, *rows)).summary["campaigns_without_course"]
    assert (len(listed), listed[0], listed[-1]) == (50, "Umumiy 01", "Umumiy 50")


def test_course_that_was_added_later(imports: Imports, db: Session) -> None:
    content = csv_file(BY_CAMPAIGN, (MASSAJ, "2026-12-01", "9"))
    imports.load(content)
    course = make_course(db, "Massaj")
    db.commit()
    assert counts(imports.load(content)) == (0, 1, 0, 0)
    assert stored(db, "course_id") == [(course.id,)]


# --- Wrong rows -------------------------------------------------------------------------------------------


def test_wrong_rows_do_not_stop_the_others(imports: Imports, db: Session) -> None:
    batch = imports.load(
        csv_file(
            BY_AD,
            (MASSAJ, "22-45", "Video 1", "2026-12-01", "6.00"),
            ("", "22-45", "Video 1", "2026-12-01", "1.00"),
            (MASSAJ, "22-45", "Video 1", "kecha", "1.00"),
            (MASSAJ, "22-45", "Video 1", "2026-12-02", "x"),
            (MASSAJ, "22-45", "Video 1", "2026-12-03", "2.00"),
        )
    )
    assert counts(batch) == (2, 0, 0, 3)
    assert batch.errors == [
        {"row": 3, "column": "campaign", "code": "campaign_missing", "params": {"sheet": ""}},
        {"row": 4, "column": "day", "code": "day_invalid", "params": {"sheet": ""}},
        {"row": 5, "column": "spend", "code": "spend_invalid", "params": {"sheet": ""}},
    ]
    assert total(db) == 8


def test_overlong_names_are_cut(imports: Imports, db: Session) -> None:
    """They would not fit into the index of the table; two that differ only behind the cut are one."""
    long_name = "Лид " * 1000
    content = csv_file(BY_CAMPAIGN, *[(long_name + end, "2026-12-01", "2.00") for end in ("bir", "ikki")])
    assert counts(imports.load(content)) == (1, 0, 1, 0)
    [(name, spend)] = stored(db, "campaign", "spend")
    assert (name, spend) == (long_name[:400], 4)
    assert counts(imports.load(content)) == (0, 0, 2, 0)
