"""Advertising costs of one week, worked out by hand.

day  campaign      ad set  spend  impressions  clicks  reported leads  course
14   Lid | Massaj  22-45   10.00  1000         50      4               Massaj
15   Lid | Massaj  22-45    5.50   600         20      2               Massaj
15   Lid | Massaj  Yaqin    4.50   400         30      0               Massaj
16   Lid | SMM     22-45    8.00   800          –      0               SMM
17   Umumiy        –        2.00     –          –      –               –

lead  course  source  status    in the voucher system
1     Massaj  meta    keladi    yes
2     Massaj  meta    keladi    no
3     Massaj  meta    rad etdi  no
4, 5  Massaj  site    –         no
6     SMM     meta    keladi    no
7     SMM     meta    –         no
8     –       meta    –         yes
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from typing import Any, NamedTuple

import pytest
from sqlalchemy.orm import Session

from app.models import ImportBatch
from app.models.enums import ImportKind, ImportStatus, LeadStatus, SourceCode
from app.services.metrics.ads import (
    AdCosts,
    AdResult,
    AdSummary,
    NoSpend,
    SpendDay,
    ad_summary,
    campaigns,
    daily_spend,
)
from app.services.metrics.coverage import Coverage
from app.services.metrics.filters import UNKNOWN, Filters, Gap
from app.services.metrics.leads import LeadCounts, StatusCounts
from tests.factories import (
    make_ad,
    make_citizen,
    make_course,
    make_district,
    make_event,
    make_lead,
    make_match,
    make_operator,
    make_source,
    tashkent,
)


def december(day: int) -> date:
    return date(2026, 12, day)


WEEK = Filters(december(14), december(20))


class World(NamedTuple):
    massaj: int
    smm: int
    meta: int
    site: int


@pytest.fixture
def world(db: Session) -> World:
    massaj, smm = make_course(db, "Massaj").id, make_course(db, "SMM").id
    leads: list[tuple[int | None, SourceCode, LeadStatus | None, bool]] = [
        (massaj, SourceCode.META_FORM, LeadStatus.KELADI, True),
        (massaj, SourceCode.META_FORM, LeadStatus.KELADI, False),
        (massaj, SourceCode.META_FORM, LeadStatus.RAD_ETDI, False),
        (massaj, SourceCode.SITE, None, False),
        (massaj, SourceCode.SITE, None, False),
        (smm, SourceCode.META_FORM, LeadStatus.KELADI, False),
        (smm, SourceCode.META_FORM, None, False),
        (None, SourceCode.META_FORM, None, True),
    ]
    for course, source, status, is_found in leads:
        at = tashkent(december(20), "23:59")
        lead = make_lead(db, received_at=at, source=source, course_id=course, current_status=status)
        make_match(db, lead, make_citizen(db) if is_found else None)
    later = make_lead(db, received_at=tashkent(december(21), "00:00"), course_id=massaj)
    make_event(db, later)  # the work of the operators is known, so the statuses above mean something
    make_lead(db, received_at=tashkent(december(1), "10:00"))  # the history of the channel begins earlier

    first, near = (
        {"campaign": "Lid | Massaj", "ad_set": "22-45"},
        {"campaign": "Lid | Massaj", "ad_set": "Yaqin"},
    )
    make_ad(
        db, december(14), "10.00", **first, impressions=1000, clicks=50, reported_leads=4, course_id=massaj
    )
    make_ad(db, december(15), "5.50", **first, impressions=600, clicks=20, reported_leads=2, course_id=massaj)
    make_ad(db, december(15), "4.50", **near, impressions=400, clicks=30, reported_leads=0, course_id=massaj)
    make_ad(
        db,
        december(16),
        "8.00",
        campaign="Lid | SMM",
        ad_set="22-45",
        impressions=800,
        reported_leads=0,
        course_id=smm,
    )
    make_ad(db, december(17), "2.00", campaign="Umumiy")
    make_ad(db, december(13), "99.00", campaign="Oldingi hafta", course_id=massaj)
    make_ad(db, december(21), "77.00", campaign="Keyingi hafta", course_id=massaj)
    return World(massaj, smm, make_source(db).id, make_source(db, SourceCode.SITE).id)


def _pick(rows: Iterable[object], *names: str) -> list[tuple[Any, ...]]:
    """The named fields of every row."""
    return [tuple(getattr(row, name) for name in names) for row in rows]


def _costs(db: Session, filters: Filters) -> tuple[Any, ...]:
    """Spend and costs of the only currency."""
    summary = ad_summary(db, filters)
    assert summary.reason is None
    ((currency, *numbers),) = _pick(
        summary.costs, "currency", "spend", "per_lead", "per_keladi", "per_voucher"
    )
    assert currency == "USD"
    return tuple(numbers)


# --------------------------------------------------------------------------------------------- summary
def test_costs_of_a_week(db: Session, world: World) -> None:
    assert ad_summary(db, WEEK) == AdSummary(
        costs=(
            AdCosts(
                currency="USD",
                spend=Decimal(30),  # 10 + 5.50 + 4.50 + 8 + 2
                per_lead=Decimal("3.75"),  # 30 / 8
                per_keladi=Decimal(10),  # 30 / 3
                per_voucher=Decimal(15),  # 30 / 2
            ),
        ),
        reason=None,
        first_day=december(14),
        last_day=december(20),
        leads=LeadCounts(8, 8, 0, StatusCounts(keladi=3, rad_etdi=1, no_status=4)),
        coverage=Coverage(leads=8, found=2, to_check=0, several=0),
    )


def test_costs_of_courses(db: Session, world: World) -> None:
    def of_courses(*course_ids: int) -> tuple[Any, ...]:
        return _costs(db, Filters(WEEK.first, WEEK.last, course_ids=course_ids))

    assert of_courses(world.massaj) == (20, 4, 10, 20)  # 5 leads, 2 keladi, 1 found
    assert of_courses(world.smm) == (8, 4, 8, None)  # 2 leads, 1 keladi, nobody found
    assert of_courses(world.massaj, world.smm) == (28, 4, Decimal(28) / 3, 28)  # 7, 3, 1


def test_costs_of_the_meta_form(db: Session, world: World) -> None:
    form = Filters(WEEK.first, WEEK.last, source_ids=(world.meta,))
    assert _costs(db, form) == (30, 5, 10, 15)  # 6 leads, 3 keladi, 2 found
    both = Filters(WEEK.first, WEEK.last, source_ids=(world.meta, world.site))
    assert _costs(db, both) == (30, Decimal("3.75"), 10, 15)


def test_currencies_are_never_added_up(db: Session, world: World) -> None:
    make_ad(db, december(18), "100000", currency="UZS")
    assert _pick(ad_summary(db, WEEK).costs, "currency", "spend", "per_lead") == [
        ("USD", 30, Decimal("3.75")),
        ("UZS", 100_000, 12_500),
    ]


def test_costs_that_nobody_can_know_yet(db: Session) -> None:
    make_ad(db, december(14), "10.00")
    lead = make_lead(db, received_at=tashkent(december(14)), current_status=LeadStatus.KELADI)
    assert _costs(db, WEEK) == (10, 10, None, None)  # neither the work of the operators nor a voucher list
    make_event(db, lead)
    assert _costs(db, WEEK) == (10, 10, 10, None)
    # Money was spent on a course, but nobody has asked for it.
    make_ad(db, december(14), "3.00", course_id=(smm := make_course(db, "SMM").id))
    assert _costs(db, Filters(WEEK.first, WEEK.last, course_ids=(smm,))) == (3, None, None, None)


def test_a_page_that_does_not_show_vouchers_has_none_counted(db: Session, world: World) -> None:
    summary = ad_summary(db, WEEK, count_vouchers=None)
    assert summary.coverage is None
    assert _pick(summary.costs, "per_lead", "per_voucher") == [(Decimal("3.75"), None)]


# ---------------------------------------------------------------- the reports and the leads end on other days
def test_costs_only_look_at_the_days_of_the_reports(db: Session) -> None:
    """The report ends on the 15th: the leads of the 16th were not paid with this money."""
    make_ad(db, december(14), "6.00")
    make_ad(db, december(15), "4.00")
    for day in (13, 14, 15, 16, 16, 16):
        make_event(db, make_lead(db, received_at=tashkent(december(day)), current_status=LeadStatus.KELADI))
    summary = ad_summary(db, Filters(december(10), december(20)))
    assert (summary.first_day, summary.last_day) == (december(14), december(15))
    assert _pick(summary.costs, "spend", "per_lead", "per_keladi") == [(10, 5, 5)]


def test_costs_only_look_at_the_days_of_the_leads(db: Session) -> None:
    """The report ends on the 18th, the newest lead came on the 16th at nine: what was spent on the 17th and
    the 18th has brought leads that nobody has loaded yet."""
    for day, spend in ((14, "6.00"), (15, "4.00"), (16, "2.00"), (17, "50.00"), (18, "70.00")):
        make_ad(db, december(day), spend, campaign="Lid", impressions=100)
    for day in (14, 15, 15, 16):
        lead = make_lead(db, received_at=tashkent(december(day), "09:00"))
    summary = ad_summary(db, WEEK)
    assert (summary.first_day, summary.last_day) == (
        december(14),
        december(16),
    )  # a day that is not over counts
    assert _pick(summary.costs, "spend", "per_lead") == [(12, 3)]  # not 132 / 4 = 33
    # The other tables of the page are about the same days and add up to the same sum.
    assert [day.spend for day in daily_spend(db, WEEK)] == [6, 4, 2, None, None, None, None]
    assert _pick(campaigns(db, WEEK), "spend", "impressions") == [(12, 300)]

    # A comment of the 17th: the data reach until then, and no lead arrived on that day.
    make_event(db, lead, occurred_at=tashkent(december(17), "08:00"))
    summary = ad_summary(db, WEEK)
    assert summary.last_day == december(17)
    assert _pick(summary.costs, "spend", "per_lead") == [(62, Decimal("15.5"))]


def test_spend_after_the_newest_lead_has_a_reason_of_its_own(db: Session) -> None:
    massaj, smm = make_course(db, "Massaj").id, make_course(db, "SMM").id
    make_ad(db, december(14), "10.00", course_id=massaj)
    make_ad(db, december(18), "20.00", course_id=smm)
    later = Filters(december(17), december(20))
    # Without a single lead every price is unknown.
    assert ad_summary(db, WEEK) == AdSummary((), NoSpend.LEADS_NOT_LOADED)
    for day in (december(14), december(16)):
        make_lead(db, received_at=tashkent(day), course_id=massaj)
    assert ad_summary(db, WEEK).reason is None
    assert ad_summary(db, later) == AdSummary((), NoSpend.LEADS_NOT_LOADED)
    assert (daily_spend(db, later), campaigns(db, later)) == ([], [])
    # The campaign of SMM began when the leads had already ended.
    of_smm = Filters(WEEK.first, WEEK.last, course_ids=(smm,))
    assert ad_summary(db, of_smm) == AdSummary((), NoSpend.LEADS_NOT_LOADED)
    # Where no report reaches, the leads are not what is missing.
    assert ad_summary(db, Filters(december(19), december(20))) == AdSummary((), NoSpend.NO_DATA)


def test_spend_before_the_oldest_lead_is_left_out(db: Session) -> None:
    """The report covers the whole year, the history of the channel only the last weeks."""
    make_ad(db, december(14), "90.00")
    make_ad(db, december(16), "10.00")
    for day in (december(16), december(17)):
        make_lead(db, received_at=tashkent(day))
    make_ad(db, december(17), "2.00")
    summary = ad_summary(db, WEEK)
    assert (summary.first_day, summary.last_day) == (december(16), december(17))
    assert _pick(summary.costs, "spend", "per_lead") == [(12, 6)]
    assert sum(day.spend or 0 for day in daily_spend(db, WEEK)) == 12
    # Not a day of these has any leads.
    early = Filters(december(14), december(15))
    assert ad_summary(db, early) == AdSummary((), NoSpend.LEADS_NOT_LOADED)


def _report(db: Session, first: date, last: date) -> None:
    """What an import remembers about its days."""
    summary = {"first_day": first.isoformat(), "last_day": last.isoformat()}
    about = {"file_name": "hisobot.csv", "sha256": f"{first}{last}", "summary": summary}
    db.add(ImportBatch(kind=ImportKind.ADS, status=ImportStatus.DONE, **about))
    db.flush()


def test_days_between_two_reports_are_left_out(db: Session) -> None:
    """Every day brings two leads and costs 2.00, but nobody uploaded the report of the 6th to the 12th."""
    for day in range(1, 21):
        for hour in ("10:00", "11:00"):
            make_lead(db, received_at=tashkent(f"2026-12-{day:02}", hour))
        if day <= 5 or day >= 13:
            make_ad(db, december(day), "2.00", campaign="Lid")
    _report(db, december(13), december(20))
    _report(db, december(1), december(5))
    _report(db, december(2), december(3))  # an older one that the others contain

    summary = ad_summary(db, Filters(december(1), december(20)))
    assert [(cost.spend, cost.per_lead) for cost in summary.costs] == [(Decimal("26.00"), Decimal("1.00"))]
    assert summary.leads is not None
    assert (summary.leads.leads, summary.leads.persons) == (26, 26)
    assert (summary.first_day, summary.last_day) == (december(1), december(20))
    assert summary.gaps == (Gap(december(6), december(12)),)
    days = daily_spend(db, Filters(december(1), december(20)))
    assert [day.day.day for day in days if day.spend is None] == [6, 7, 8, 9, 10, 11, 12]

    # A period that begins or ends in the gap is about the days beside it only.
    late = ad_summary(db, Filters(december(8), december(14)))
    assert (late.first_day, late.last_day, late.gaps) == (december(13), december(14), ())
    early = ad_summary(db, Filters(december(4), december(12)))
    assert (early.first_day, early.last_day) == (december(4), december(5))
    assert early.costs[0].per_lead == 1
    assert ad_summary(db, Filters(december(7), december(11))) == AdSummary((), NoSpend.NO_DATA)


def test_a_short_pause_between_two_reports_is_no_gap(db: Session) -> None:
    """Nobody advertises at the weekend, so the first report ends on Friday and the next begins on Monday."""
    for day in range(14, 23):
        make_lead(db, received_at=tashkent(f"2026-12-{day}"))
    for day in (14, 18, 21, 22):
        make_ad(db, december(day), "9.00")
    _report(db, december(14), december(18))
    _report(db, december(21), december(22))
    summary = ad_summary(db, Filters(december(14), december(22)))
    assert summary.gaps == ()
    assert summary.costs[0].per_lead == 4


def test_whole_days_whatever_the_time_of_the_comparison(db: Session) -> None:
    """The home page compares half a day with half a day. Reports know no time: prices stay by whole days."""
    make_ad(db, december(14), "10.00")
    for clock in ("09:00", "20:00"):
        make_lead(db, received_at=tashkent(december(14), clock))
    today = Filters(december(15), december(15))
    before = today.shifted(-1, tashkent(december(15), "12:00"))
    assert before.until == tashkent(december(14), "12:00")
    assert _costs(db, before) == (10, 5, None, None)
    assert ad_summary(db, before, as_of=tashkent(december(14), "23:00")) == ad_summary(db, before)


# ------------------------------------------------------------------------------------------ no answer
def test_spend_that_cannot_be_attributed(db: Session, world: World) -> None:
    district, operator = make_district(db).id, make_operator(db).id
    for chosen in (
        {"district_ids": (district,)},
        {"district_ids": (UNKNOWN,)},
        {"operator_ids": (operator,)},
        {"operator_ids": (UNKNOWN,)},
        {"source_ids": (world.site,)},
        {"source_ids": (world.meta,), "operator_ids": (operator,)},
        {"course_ids": (UNKNOWN,)},  # "Umumiy" was not paid for the leads without a course
        {"course_ids": (UNKNOWN, world.massaj)},
    ):
        filters = Filters(WEEK.first, WEEK.last, **chosen)
        assert ad_summary(db, filters) == AdSummary((), NoSpend.NOT_ATTRIBUTABLE)
        assert daily_spend(db, filters) == []
        assert campaigns(db, filters) == []


def test_no_report_for_the_filters(db: Session, world: World) -> None:
    """Nor is there any later one, so loading more leads would not help."""
    no_campaign = make_course(db, "Dizayn").id
    make_lead(db, received_at=tashkent(december(14)), course_id=no_campaign)
    for filters in (
        Filters(date(2026, 1, 1), date(2026, 1, 31)),
        Filters(WEEK.first, WEEK.last, course_ids=(no_campaign,)),
    ):
        assert ad_summary(db, filters) == AdSummary((), NoSpend.NO_DATA)
        assert daily_spend(db, filters) == []
        assert campaigns(db, filters) == []


# ------------------------------------------------------------------------------------------------ days
def test_spend_by_day(db: Session, world: World) -> None:
    days = daily_spend(db, Filters(december(12), december(22)))
    assert days[1] == SpendDay(december(13), "USD", Decimal(99))
    assert [(day.day.day, day.spend) for day in days] == [
        (12, None),  # the reports begin on the 13th
        (13, 99),
        (14, 10),
        (15, 10),  # 5.50 + 4.50
        (16, 8),
        (17, 2),
        (18, 0),  # inside the reports: nothing was spent
        (19, 0),
        (20, 0),
        (21, 77),
        (22, None),  # and end on the 21st
    ]


def test_spend_by_day_of_one_course(db: Session, world: World) -> None:
    days = daily_spend(db, Filters(WEEK.first, december(17), course_ids=(world.smm,)))
    assert [day.spend for day in days] == [0, 0, 8, 0]


def test_every_currency_has_all_days(db: Session, world: World) -> None:
    make_ad(db, december(16), "100000", currency="UZS")
    days = daily_spend(db, Filters(december(16), december(17)))
    assert _pick(days, "currency", "day", "spend") == [
        ("USD", december(16), 8),
        ("USD", december(17), 2),
        ("UZS", december(16), 100_000),
        ("UZS", december(17), 0),
    ]


# ------------------------------------------------------------------------------------------- campaigns
def test_campaigns(db: Session, world: World) -> None:
    rows = campaigns(db, WEEK)
    assert rows == [
        AdResult("Lid | Massaj", None, "USD", Decimal(20), impressions=2000, clicks=100, reported_leads=6),
        AdResult("Lid | SMM", None, "USD", Decimal(8), impressions=800, clicks=None, reported_leads=0),
        AdResult("Umumiy", None, "USD", Decimal(2), impressions=None, clicks=None, reported_leads=None),
    ]
    assert [row.click_rate for row in rows] == [0.05, None, None]  # 100 / 2000
    assert [row.per_reported_lead for row in rows] == [Decimal(20) / 6, None, None]


def test_ad_sets(db: Session, world: World) -> None:
    rows = campaigns(db, WEEK, by_ad_set=True)
    assert _pick(rows, "campaign", "ad_set", "spend", "reported_leads") == [
        ("Lid | Massaj", "22-45", Decimal("15.50"), 6),
        ("Lid | SMM", "22-45", 8, 0),
        ("Lid | Massaj", "Yaqin", Decimal("4.50"), 0),
        ("Umumiy", None, 2, None),
    ]
    assert [row.click_rate for row in rows] == [70 / 1600, None, 0.075, None]


def test_campaigns_of_one_course(db: Session, world: World) -> None:
    def names(*course_ids: int) -> list[str]:
        return [row.campaign for row in campaigns(db, Filters(WEEK.first, WEEK.last, course_ids=course_ids))]

    assert names(world.smm) == ["Lid | SMM"]
    assert names(world.smm, world.massaj) == ["Lid | Massaj", "Lid | SMM"]


def test_a_part_of_the_impressions_is_not_a_sum(db: Session) -> None:
    """The report of the 14th has the column, the one of the 15th does not."""
    for day in (december(14), december(16)):
        make_lead(db, received_at=tashkent(day))
    make_ad(db, december(14), "3", impressions=100, clicks=5)
    make_ad(db, december(15), "4", clicks=6)
    assert _pick(campaigns(db, WEEK), "spend", "impressions", "clicks", "click_rate") == [(7, None, 11, None)]


def test_campaign_in_two_currencies_is_two_rows(db: Session) -> None:
    for day in (december(14), december(16)):
        make_lead(db, received_at=tashkent(day))
    make_ad(db, december(14), "3")
    make_ad(db, december(15), "50000", currency="UZS")
    assert _pick(campaigns(db, WEEK), "currency", "spend") == [("USD", 3), ("UZS", 50_000)]
