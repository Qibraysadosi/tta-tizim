"""The attendance sheet of December 2026, worked out by hand. The 1st is a Tuesday.

student         district   lessons in December                               total
Aliyev Vali     Yunusobod  1st 4, 2nd absent, 3rd 4 in one group             10.5
                           and 2.5 in another
Zokirov Bobur   Yunusobod  1st absent                                        0
O'rinova Guli   –          15th 2                                            2
Shodiyev Anvar  Yunusobod  31st 4 (30 November and 1 January do not count)   4
Choriyev Jasur  Chilonzor  1st 3.5                                           3.5
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import NamedTuple

import pytest
from sqlalchemy.orm import Session

from app.services.metrics.filters import UNKNOWN
from app.services.metrics.tabel import TabelData, TabelRow, month_table
from tests.factories import make_attendance, make_citizen, make_district, make_group


class World(NamedTuple):
    yunusobod: int
    chilonzor: int
    aliyev: int


def december(day: int) -> date:
    return date(2026, 12, day)


@pytest.fixture
def world(db: Session) -> World:
    yunusobod, chilonzor = make_district(db, "Yunusobod").id, make_district(db, "Chilonzor").id
    massaj, smm = make_group(db, "MAS-02"), make_group(db, "SMM-01")

    choriyev = make_citizen(db, "Choriyev Jasur", group_id=smm.id, district_id=chilonzor)
    make_attendance(db, choriyev, december(1), "3.5")
    shodiyev = make_citizen(db, "Shodiyev Anvar", group_id=smm.id, district_id=yunusobod)
    for day in (date(2026, 11, 30), december(31), date(2027, 1, 1)):
        make_attendance(db, shodiyev, day)
    orinova = make_citizen(db, "O'rinova Guli", group_id=massaj.id)
    make_attendance(db, orinova, december(15), "2")
    zokirov = make_citizen(db, "Zokirov Bobur", group_id=massaj.id, district_id=yunusobod)
    make_attendance(db, zokirov, december(1), "0")
    aliyev = make_citizen(db, "Aliyev Vali", group_id=massaj.id, district_id=yunusobod)
    for number, hours in ((3, "4"), (1, "4"), (2, "0")):
        make_attendance(db, aliyev, december(number), hours)
    make_attendance(db, aliyev, december(3), "2.5", smm)

    begona = make_citizen(db, "Begonayev Bek", group_id=massaj.id, district_id=yunusobod, is_ours=False)
    eski = make_citizen(db, "Eskiyev Eldor", group_id=massaj.id, district_id=yunusobod, is_active=False)
    for stranger in (begona, eski):
        make_attendance(db, stranger, december(1))
    make_citizen(db, "Kelmagan Komil", group_id=massaj.id, district_id=yunusobod)
    return World(yunusobod, chilonzor, aliyev.id)


def _totals(data: TabelData) -> list[tuple[str, Decimal]]:
    return [(row.full_name, row.total) for row in data.rows]


def test_all_students_by_name(db: Session, world: World) -> None:
    data = month_table(db, 2026, 12)
    assert (data.year, data.month) == (2026, 12)
    assert _totals(data) == [
        ("Aliyev Vali", Decimal("10.5")),
        ("Zokirov Bobur", Decimal(0)),
        ("O'rinova Guli", Decimal(2)),
        ("Shodiyev Anvar", Decimal(4)),
        ("Choriyev Jasur", Decimal("3.5")),
    ]


def test_hours_of_every_day(db: Session, world: World) -> None:
    rows = month_table(db, 2026, 12).rows
    nothing = (None,) * 28
    assert rows[0] == TabelRow(
        citizen_id=world.aliyev,
        full_name="Aliyev Vali",
        hours=(Decimal(4), Decimal(0), Decimal("6.5"), *nothing),  # the 3rd: 4 + 2.5
        total=Decimal("10.5"),
    )
    assert rows[3].hours == (*nothing, None, None, Decimal(4))  # the 31st


def test_districts(db: Session, world: World) -> None:
    def names(*district_ids: int) -> list[str]:
        return [row.full_name for row in month_table(db, 2026, 12, district_ids).rows]

    assert names(world.yunusobod) == ["Aliyev Vali", "Zokirov Bobur", "Shodiyev Anvar"]
    assert names(world.chilonzor, UNKNOWN) == ["O'rinova Guli", "Choriyev Jasur"]
    assert names(999) == []


def test_namesakes_stay_two_rows(db: Session) -> None:
    group = make_group(db)
    for hours in ("4", "2"):
        citizen = make_citizen(db, "Karimova Dilnoza", group_id=group.id)
        make_attendance(db, citizen, december(1), hours)
    assert _totals(month_table(db, 2026, 12)) == [
        ("Karimova Dilnoza", Decimal(4)),
        ("Karimova Dilnoza", Decimal(2)),
    ]


@pytest.mark.parametrize(
    ("year", "month", "days", "weekends"),
    [
        (2026, 12, 31, [5, 6, 12, 13, 19, 20, 26, 27]),
        (2026, 2, 28, [1, 7, 8, 14, 15, 21, 22, 28]),  # begins on a Sunday and ends on a Saturday
        (2028, 2, 29, [5, 6, 12, 13, 19, 20, 26, 27]),
    ],
)
def test_days_of_a_month(db: Session, year: int, month: int, days: int, weekends: list[int]) -> None:
    data = month_table(db, year, month)
    assert [day.day for day in data.days] == [date(year, month, n) for n in range(1, days + 1)]
    assert [day.day.day for day in data.days if day.is_weekend] == weekends
    assert data.rows == ()
