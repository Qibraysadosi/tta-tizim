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

from app.models.enums import LeadStatus, SourceCode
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
from app.services.metrics.filters import UNKNOWN, Filters
from app.services.metrics.leads import LeadCounts, StatusCounts
from tests.factories import (
    make_ad,
    make_citizen,
    make_course,
    make_district,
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
    make_lead(db, received_at=tashkent(december(21), "00:00"), course_id=massaj)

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
        coverage=Coverage(leads=8, found=2, to_check=0),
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


def test_spend_without_leads_or_vouchers(db: Session) -> None:
    make_ad(db, december(14), "10.00")
    assert _costs(db, WEEK) == (10, None, None, None)
    make_lead(db, received_at=tashkent(december(14)), current_status=LeadStatus.KELADI)
    assert _costs(db, WEEK) == (10, 10, 10, None)  # no voucher list yet


def test_costs_only_look_at_the_days_of_the_reports(db: Session) -> None:
    """The report ends on the 15th: the leads of the 16th were not paid with this money."""
    make_ad(db, december(14), "6.00")
    make_ad(db, december(15), "4.00")
    for day in (13, 14, 15, 16, 16, 16):
        make_lead(db, received_at=tashkent(december(day)), current_status=LeadStatus.KELADI)
    summary = ad_summary(db, Filters(december(10), december(20)))
    assert (summary.first_day, summary.last_day) == (december(14), december(15))
    assert _pick(summary.costs, "spend", "per_lead", "per_keladi") == [(10, 5, 5)]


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
    make_ad(db, december(14), "3", impressions=100, clicks=5)
    make_ad(db, december(15), "4", clicks=6)
    assert _pick(campaigns(db, WEEK), "spend", "impressions", "clicks", "click_rate") == [(7, None, 11, None)]


def test_campaign_in_two_currencies_is_two_rows(db: Session) -> None:
    make_ad(db, december(14), "3")
    make_ad(db, december(15), "50000", currency="UZS")
    assert _pick(campaigns(db, WEEK), "currency", "spend") == [("USD", 3), ("UZS", 50_000)]
