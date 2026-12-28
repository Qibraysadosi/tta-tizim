"""Defects of eight cards.

card  phones            course text      course  district text  district   parsed        repeated
1     valid             "massaj"         Massaj  "yunusobod"    Yunusobod  ok            –
2     broken            "ingliz tili"    –       "metro oldi"   –          ok            –
3     broken and valid  "massaj, smm"    Massaj  –              –          ok            of card 1
4     –                 –                –       –              –          unrecognised  –
5     valid             "   "            –       ""             –          partial       –
6     valid             –                Massaj  –              Yunusobod  ok            of card 1
7     –                 "hali bilmayman" –       "yunusobod"    Yunusobod  ok            –
8     valid             "massaj"         Massaj  "yunusobod"    Yunusobod  ok            –
"""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.models import LeadPhone
from app.models.enums import ParseState
from app.services.metrics.filters import UNKNOWN, Filters
from app.services.metrics.quality import DataQuality, Defect, data_quality
from tests.factories import make_course, make_district, make_lead, phone

DAY = date(2026, 12, 22)


@pytest.fixture
def massaj(db: Session) -> int:
    course, district = make_course(db, "Massaj").id, make_district(db, "Yunusobod").id
    good: dict[str, Any] = {
        "raw_course": "massaj",
        "course_id": course,
        "raw_district": "yunusobod",
        "district_id": district,
    }
    first = make_lead(db, phones=[phone(1)], **good)
    second = make_lead(db, raw_course="ingliz tili", raw_district="metro oldi")
    third = make_lead(
        db, phones=[phone(1)], raw_course="massaj, smm", course_id=course, duplicate_of_id=first.id
    )
    for lead in (second, third):
        db.add(LeadPhone(lead_id=lead.id, position=5, raw="00 111", is_valid=False))
    make_lead(db, parse_state=ParseState.UNRECOGNIZED)
    make_lead(db, phones=[phone(5)], raw_course="   ", raw_district="", parse_state=ParseState.PARTIAL)
    make_lead(db, phones=[phone(1)], course_id=course, district_id=district, duplicate_of_id=first.id)
    make_lead(db, raw_course="hali bilmayman", raw_district="yunusobod", district_id=district)
    make_lead(db, phones=[phone(8)], **good)
    db.flush()
    return course


def test_defects_of_a_day(db: Session, massaj: int) -> None:
    assert data_quality(db, Filters(DAY, DAY)) == DataQuality(
        cards=8,
        no_valid_phone=Defect(3, 0.375),  # 2, 4 and 7; card 3 has a second number that is right
        unknown_course=Defect(2, 0.25),  # 2 and 7
        no_course=Defect(2, 0.25),  # 4 and 5; card 6 came through the API with a ready course
        unknown_district=Defect(1, 0.125),  # 2
        no_district=Defect(3, 0.375),  # 3, 4 and 5
        without_course=Defect(3, 0.375),  # 2, 5 and 7: whether card 4 names one, nobody has read
        without_district=Defect(3, 0.375),  # 2, 3 and 5
        unrecognized=Defect(1, 0.125),
        duplicates=Defect(2, 0.25),  # 3 and 6
    )


def test_defects_follow_the_filters(db: Session, massaj: int) -> None:
    quality = data_quality(db, Filters(DAY, DAY, course_ids=(massaj,)))  # 1, 3, 6 and 8
    assert quality is not None
    assert (quality.cards, quality.duplicates) == (4, Defect(2, 0.5))
    assert quality.no_valid_phone == quality.unrecognized == Defect(0, 0.0)  # a real zero
    unknown = data_quality(db, Filters(DAY, DAY, course_ids=(UNKNOWN,)))  # 2, 4, 5 and 7
    assert unknown is not None
    assert (unknown.cards, unknown.unrecognized) == (4, Defect(1, 0.25))


def test_nothing_to_judge(db: Session, massaj: int) -> None:
    nobody = data_quality(db, Filters(DAY, DAY, course_ids=(999,)))
    assert nobody is not None
    assert (nobody.cards, nobody.no_course) == (0, Defect(0, None))
    assert data_quality(db, Filters(date(2026, 1, 1), date(2026, 1, 31))) is None
