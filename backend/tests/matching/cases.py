"""TZ appendix C, row by row. The same table is run through the engine and through the database service."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.models.enums import MatchFlag, MatchRule
from app.services.app_settings import MatchingSettings
from app.services.matching import Candidate, Subject
from tests.matching.helpers import (
    BUXGALTERIYA,
    CHECK,
    D1,
    D2,
    DAY,
    MASSAJ,
    MULTIPLE,
    NO_NAME,
    Q1,
    Q2A,
    Q2B,
    Q3,
    A,
    B,
    C,
    citizen,
    lead,
)


@dataclass(frozen=True)
class Case:
    """`rule` None means "yo'q". Every subject of the case must get the same answer."""

    number: str
    subjects: tuple[Subject, ...]
    citizens: tuple[Candidate, ...]
    rule: MatchRule | None
    citizen_id: int | None = None
    flags: tuple[MatchFlag, ...] = ()
    settings: MatchingSettings = field(default_factory=MatchingSettings)


_TWO_IN_ACCOUNTING_AND_MASSAGE = (
    citizen(1, "Каримова Дилноза", B, course=MASSAJ, added=D1 + DAY, voucher=D1 + DAY),
    citizen(2, "Раҳимова Дилноза", C, course=BUXGALTERIYA, added=D1 + DAY, voucher=D2 + DAY),
)

CASES = (
    Case("S1", (lead("Karimova Dilnoza", A),), (citizen(1, "Каримова Дилноза Алишер қизи", B),), Q1, 1),
    Case(
        "S2",
        (lead("Karimova Dilnoza", A, courses=[MASSAJ]),),
        (citizen(1, "Ҳасанова Малика", A, course=MASSAJ, added=D1 + DAY, voucher=D1 + DAY),),
        None,
    ),
    Case("S3", (lead("Dilnoza", A),), (citizen(1, "Каримова Дилноза", A, added=D1 + DAY),), Q2A, 1),
    Case(
        "S4",
        (lead("Dilnoza", A, courses=[MASSAJ]),),
        (citizen(1, "Каримова Дилноза", A, course=MASSAJ, added=D1 - DAY, voucher=D2 - DAY),),
        None,
    ),
    Case("S5", (lead("Dilnoza", A),), (citizen(1, "Каримова Дилноза", B, added=D1 + DAY),), Q2B, 1, (CHECK,)),
    Case(
        "S6",
        (lead("Dilnoza", A, courses=[MASSAJ]),),
        (
            citizen(1, "Каримова Дилноза", B, course=BUXGALTERIYA, added=D1 + DAY, voucher=D1 + DAY),
            citizen(2, "Раҳимова Дилноза", C, course=BUXGALTERIYA, added=D1 + DAY, voucher=D1 + DAY),
        ),
        None,
    ),
    Case("S7", (lead("Dilnoza", courses=[BUXGALTERIYA]),), _TWO_IN_ACCOUNTING_AND_MASSAGE, Q3, 2, (CHECK,)),
    Case(
        "S8",
        (lead("Dilnoza", courses=[BUXGALTERIYA]),),
        (citizen(1, "Каримова Дилноза", B, course=BUXGALTERIYA, added=D2, voucher=D2),),
        Q3,
        1,
        (CHECK,),
    ),
    Case(
        "S9",
        (lead("Dilnoza", courses=[MASSAJ]),),
        (
            citizen(1, "Каримова Дилноза", course=BUXGALTERIYA, added=D2, voucher=D2 + DAY),
            citizen(2, "Раҳимова Дилноза", course=BUXGALTERIYA, added=D2, voucher=D2 + DAY),
        ),
        None,
    ),
    Case("S10", (lead("Tursunov Bekzod Anvar o'g'li"),), (citizen(1, "Турсунов Бекзод Анварович"),), Q1, 1),
    Case("S11", (lead("Vali Aliyev"),), (citizen(1, "Алиев Вали"),), Q1, 1),
    Case("S12", (lead("Xasanov Jasur"),), (citizen(1, "Ҳасанов Жасур"),), Q1, 1),
    Case(
        "S13",
        (lead("Karimova Dilnoza", A, courses=[MASSAJ]),),
        (citizen(1, "Каримова Дилфуза", B, course=MASSAJ, added=D1 + DAY, voucher=D1 + DAY),),
        None,
    ),
    Case("S14", (lead("Karimiva Dilnoza"),), (citizen(1, "Каримова Дилноза"),), Q1, 1, (CHECK,)),
    Case("S15", (lead("Karimova Dilnoza"),), (citizen(1, "Каримова Дилноза", ours=False),), None),
    Case(
        "S15-all-institutions",
        (lead("Karimova Dilnoza"),),
        (citizen(1, "Каримова Дилноза", ours=False),),
        Q1,
        1,
        settings=MatchingSettings(all_institutions=True),
    ),
    Case(
        "S16",
        (lead("Karimova Dilnoza", A, id=1), lead("Дилноза Каримова", B, id=2)),
        (citizen(1, "Каримова Дилноза Алишер қизи", A), citizen(2, "Раҳимова Малика", B)),
        Q1,
        1,
    ),
    Case("S17", (lead("Dilnoza"),), (citizen(1, "Каримова Дилноза", B, added=D1 + DAY),), Q2B, 1, (CHECK,)),
    Case(
        "S18",
        tuple(
            lead(name, A, courses=[MASSAJ], id=i) for i, name in enumerate(("", "???", "+998 00", "D."), 1)
        ),
        (citizen(1, "Каримова Дилноза", A, course=MASSAJ, added=D1 + DAY, voucher=D1 + DAY),),
        None,
        flags=(NO_NAME,),
    ),
    Case(
        "S20",
        (lead("Dilnoza", courses=[BUXGALTERIYA]),),
        _TWO_IN_ACCOUNTING_AND_MASSAGE,
        None,
        settings=MatchingSettings(q3_enabled=False),
    ),
    Case(
        "S21",
        (lead("Karimova Dilnoza", A),),
        (citizen(1, "Каримова Дилноза", B), citizen(2, "Каримова Дилноза", C)),
        Q1,
        1,
        (MULTIPLE,),
    ),
    Case("S22", (lead("Karimova Dilnoza"),), (citizen(1, "Каримова Дилноза", added=D1 - DAY),), Q1, 1),
)
