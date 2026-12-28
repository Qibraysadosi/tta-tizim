"""Share of leads that are in the voucher system.

lead  course  district   citizen
1     Massaj  Yunusobod  found
2     Massaj  Yunusobod  found, to be checked
3     Massaj  Chilonzor  not found
4     SMM     Chilonzor  found, to be checked, but gone from the latest voucher list
5     –       –          found, one of several namesakes
6     SMM     Yunusobod  not checked yet (no row in `matches`)
"""

from __future__ import annotations

from datetime import date
from typing import NamedTuple

import pytest
from sqlalchemy.orm import Session

from app.models.enums import CitizenOrigin, MatchFlag, ParseState
from app.services.metrics.coverage import Coverage, coverage_by, voucher_coverage
from app.services.metrics.filters import UNKNOWN, Filters, GroupBy
from tests.factories import make_citizen, make_course, make_district, make_lead, make_match

DAY = date(2026, 12, 22)
TODAY = Filters(DAY, DAY)


class Ids(NamedTuple):
    massaj: int
    smm: int
    yunusobod: int
    chilonzor: int


@pytest.fixture
def ids(db: Session) -> Ids:
    massaj, smm = make_course(db, "Massaj").id, make_course(db, "SMM").id
    yunusobod, chilonzor = make_district(db, "Yunusobod").id, make_district(db, "Chilonzor").id
    first, second = (make_lead(db, course_id=massaj, district_id=yunusobod) for _ in range(2))
    citizen = make_citizen(db)
    make_match(db, first, citizen)
    # two applications of one person: both leads are covered
    make_match(db, second, citizen, flags=[MatchFlag.CHECK])
    make_match(db, make_lead(db, course_id=massaj, district_id=chilonzor))
    retired = make_citizen(db, is_active=False)
    make_match(db, make_lead(db, course_id=smm, district_id=chilonzor), retired, flags=[MatchFlag.CHECK])
    make_match(db, make_lead(db), make_citizen(db), flags=[MatchFlag.MULTIPLE])
    make_lead(db, course_id=smm, district_id=yunusobod)
    make_match(db, make_lead(db, parse_state=ParseState.UNRECOGNIZED), citizen)
    return Ids(massaj, smm, yunusobod, chilonzor)


def test_coverage_of_a_day(db: Session, ids: Ids) -> None:
    coverage = voucher_coverage(db, TODAY)
    assert coverage == Coverage(leads=6, found=3, to_check=1, several=1)  # 1, 2, 5; to check: 2; several: 5
    assert coverage.found_share == 0.5


def test_every_found_lead_has_one_kind_of_doubt_at_most(db: Session, ids: Ids) -> None:
    """The three parts of the bar on the page add up: certain, several candidates, to be checked."""
    flags = [MatchFlag.CHECK, MatchFlag.MULTIPLE]
    make_match(db, make_lead(db), make_citizen(db), flags=flags)  # is looked at anyway, so it is only there
    make_match(db, make_lead(db), make_citizen(db, is_active=False), flags=[MatchFlag.MULTIPLE])
    make_match(db, make_lead(db), flags=[MatchFlag.MULTIPLE])  # several people, but nobody was chosen
    assert voucher_coverage(db, TODAY) == Coverage(leads=9, found=4, to_check=2, several=1)


def test_coverage_by_district_and_course(db: Session, ids: Ids) -> None:
    by_district = {
        g.key: (g.coverage.found, g.coverage.to_check, g.coverage.leads)
        for g in coverage_by(db, TODAY, GroupBy.DISTRICT)
    }
    assert by_district == {ids.yunusobod: (2, 1, 3), ids.chilonzor: (0, 0, 2), None: (1, 0, 1)}
    by_course = coverage_by(db, TODAY, GroupBy.COURSE)
    assert [(g.key, g.coverage.found, g.coverage.leads) for g in by_course] == [
        (ids.massaj, 2, 3),
        (ids.smm, 0, 2),
        (None, 1, 1),
    ]
    assert [g.coverage.found_share for g in by_course] == [2 / 3, 0.0, 1.0]


def test_coverage_with_filters(db: Session, ids: Ids) -> None:
    here = Filters(DAY, DAY, course_ids=(ids.massaj, UNKNOWN), district_ids=(ids.yunusobod, ids.chilonzor))
    assert voucher_coverage(db, here) == Coverage(leads=3, found=2, to_check=1, several=0)
    nobody = voucher_coverage(db, Filters(DAY, DAY, course_ids=(999,)))
    assert nobody == Coverage(leads=0, found=0, to_check=0, several=0)
    assert nobody.found_share is None


def test_empty_period_has_no_coverage(db: Session, ids: Ids) -> None:
    january = Filters(date(2026, 1, 1), date(2026, 1, 31))
    assert voucher_coverage(db, january) is None
    assert coverage_by(db, january, GroupBy.DISTRICT) == []


def test_without_a_voucher_list_coverage_is_unknown_not_zero(db: Session) -> None:
    make_match(db, make_lead(db))
    coverage = voucher_coverage(db, TODAY)
    assert coverage == Coverage(leads=1, found=None, to_check=None, several=None)
    assert coverage.found_share is None
    assert [g.coverage.found for g in coverage_by(db, TODAY, GroupBy.COURSE)] == [None]


def test_students_of_an_attendance_file_are_no_voucher_list(db: Session) -> None:
    """The attendance was uploaded first: whoever is not in it may well be in the voucher system."""
    student = make_citizen(db, origin=CitizenOrigin.ATTENDANCE)
    make_match(db, make_lead(db), student)
    make_match(db, make_lead(db))
    assert voucher_coverage(db, TODAY) == Coverage(leads=2, found=None, to_check=None, several=None)
    make_citizen(db)
    assert voucher_coverage(db, TODAY) == Coverage(leads=2, found=1, to_check=0, several=0)
