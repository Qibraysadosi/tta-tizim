"""The matching rules beyond appendix C: order, choice among namesakes, flags, switches, explanations."""

from __future__ import annotations

import random
from datetime import date
from itertools import permutations
from typing import Any

import pytest
from sintetik.people import MALE, SURNAMES, to_cyrillic

from app.models.enums import MatchFlag, MatchRule
from app.services.app_settings import MatchingSettings
from app.services.matching import Candidate, Matcher, NotFoundReason, Subject, rules_version
from app.services.matching.engine import ENGINE_VERSION
from app.services.normalize import name_similarity, parse_name
from tests.factories import phone
from tests.matching.calibration import GRID, build_pairs, evaluate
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
    SMM,
    A,
    B,
    C,
    citizen,
    lead,
    match,
)

# --- order of the rules -------------------------------------------------------------------------------


def test_the_first_rule_that_fits_is_recorded() -> None:
    dilnoza = citizen(1, "Каримова Дилноза", A, course=MASSAJ, added=D1, voucher=D1)
    other = citizen(2, "Раҳимова Дилноза", B, course=SMM, added=D1, voucher=D1)
    assert match(lead("Karimova Dilnoza", A, courses=[MASSAJ]), [dilnoza, other]).rule == Q1
    assert match(lead("Dilnoza", A, courses=[MASSAJ]), [dilnoza, other]).rule == Q2A
    assert match(lead("Dilnoza", C, courses=[MASSAJ]), [dilnoza]).rule == Q2B
    assert match(lead("Dilnoza", C, courses=[MASSAJ]), [dilnoza, other]).rule == Q3
    assert match(lead("Dilnoza", C), [dilnoza, other]).rule is None


def test_a_full_name_never_uses_the_rules_for_first_names() -> None:
    """Another surname with the same first name and even the same phone is another person (Q1 ban)."""
    citizens = [citizen(1, "Раҳимова Дилноза", A, added=D1)]
    assert not match(lead("Karimova Dilnoza", A), citizens).is_found


def test_a_first_name_with_a_patronymic_is_still_only_a_first_name() -> None:
    citizens = [citizen(1, "Каримова Дилноза Алишер қизи", added=D1 - DAY)]
    assert not match(lead("Dilnoza Alisher qizi"), citizens).is_found
    citizens = [citizen(1, "Каримова Дилноза Алишер қизи", added=D1)]
    assert match(lead("Dilnoza Alisher qizi"), citizens).rule == Q2B


# --- dates --------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("added", "found"), [(D1 - DAY, False), (D1, True), (D1 + DAY, True), (None, False)])
def test_q2_needs_a_citizen_added_since_d1(added: date | None, found: bool) -> None:
    citizens = [citizen(1, "Каримова Дилноза", A, added=added)]
    assert match(lead("Dilnoza", A), citizens).is_found is found
    assert match(lead("Dilnoza", B), citizens).is_found is found


@pytest.mark.parametrize(
    ("voucher", "found"), [(D2 - DAY, False), (D2, True), (D2 + DAY, True), (None, False)]
)
def test_q3_needs_a_voucher_issued_since_d2(voucher: date | None, found: bool) -> None:
    citizens = [citizen(1, "Каримова Дилноза", course=MASSAJ, added=D1 - DAY, voucher=voucher)]
    assert match(lead("Dilnoza", courses=[MASSAJ]), citizens).is_found is found


def test_q1_ignores_dates_and_courses() -> None:
    citizens = [citizen(1, "Каримова Дилноза", course=SMM)]
    assert match(lead("Karimova Dilnoza", courses=[MASSAJ]), citizens).rule == Q1


# --- Q3: courses and full names -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("courses", "course", "found"),
    [
        ([MASSAJ, SMM], SMM, True),  # any of the chosen courses
        ([MASSAJ], SMM, False),
        ([], MASSAJ, False),
        ([MASSAJ], None, False),
        ([], None, False),  # two unknown courses are not the same course
    ],
)
def test_q3_compares_courses(courses: list[int], course: int | None, found: bool) -> None:
    citizens = [citizen(1, "Каримова Дилноза", course=course, voucher=D2)]
    assert match(lead("Dilnoza", courses=courses), citizens).is_found is found


def test_q3_covers_full_names_that_q1_did_not_find_but_asks_to_check() -> None:
    subject = lead("Karimova Dilnoza", courses=[MASSAJ])
    citizens = [citizen(1, "Раҳимова Дилноза", course=MASSAJ, voucher=D2)]
    result = match(subject, citizens)
    assert (result.rule, result.citizen_id, result.flags) == (Q3, 1, (CHECK,))
    assert not match(subject, citizens, q3_only_incomplete=True).is_found
    assert match(lead("Dilnoza", courses=[MASSAJ]), citizens, q3_only_incomplete=True).flags == (CHECK,)


# --- likeness of names --------------------------------------------------------------------------------

ONE_SLIP = round(name_similarity(parse_name("Karimiva Dilnoza"), parse_name("Karimova Dilnoza")), 4)


@pytest.mark.parametrize(
    ("exact", "check", "flags"),
    [
        (0.95, 0.88, (CHECK,)),
        (ONE_SLIP, 0.88, ()),  # reaching the upper limit is enough for "exact"
        (0.95, ONE_SLIP, (CHECK,)),  # reaching the lower limit is enough for "found"
        (0.95, ONE_SLIP + 0.001, None),
    ],
)
def test_thresholds(exact: float, check: float, flags: tuple[MatchFlag, ...] | None) -> None:
    result = match(
        lead("Karimiva Dilnoza"),
        [citizen(1, "Каримова Дилноза")],
        exact_threshold=exact,
        check_threshold=check,
    )
    assert result.is_found is (flags is not None)
    assert result.flags == (flags or ())
    assert result.confidence == (ONE_SLIP if result.is_found else None)
    assert result.detail["similarity"] == ONE_SLIP


def test_the_closest_name_wins_over_a_common_phone() -> None:
    citizens = [
        citizen(1, "Каримива Дилноза", A, course=MASSAJ, added=D1),
        citizen(2, "Каримова Дилноза", B),
    ]
    result = match(lead("Karimova Dilnoza", A, courses=[MASSAJ]), citizens)
    assert (result.citizen_id, result.confidence, result.flags) == (2, 1.0, ())


@pytest.mark.parametrize(
    ("written", "official"),
    [
        ("Дилноза Каримова", "Karimova Dilnoza Alisher qizi"),
        ("Kаримова Dilnoza", "Каримова Дилноза"),  # two alphabets in one name
        ("DILNOZA KARIMOVA", "Каримова Дилноза"),
        ("Yuldosheva Guzal", "Йўлдошева Гўзал"),
        ("G`ulomov O`tkir", "Ғуломов Ўткир"),
        ("Shaxnoza Xasanova", "Ҳасанова Шаҳноза"),
        ("Muhammad Ali Karimov", "Каримов Муҳаммадали Вали ўғли"),
    ],
)
def test_alphabet_order_and_spelling_do_not_matter(written: str, official: str) -> None:
    result = match(lead(written), [citizen(1, official)])
    assert (result.rule, result.confidence, result.flags) == (Q1, 1.0, ())


@pytest.mark.parametrize(
    "written", ["Dilnoza Dilnoza", "Dilnoza qizim uchun", "Дилноза 24 лет", "Имя: Дилноза"]
)
def test_words_around_a_first_name_do_not_make_it_a_full_name(written: str) -> None:
    result = match(lead(written, A), [citizen(1, "Каримова Дилноза", A, added=D1)])
    assert (result.rule, result.citizen_id, result.flags) == (Q2A, 1, ())


def test_an_initial_is_not_the_father() -> None:
    result = match(lead("Karimova Dilnoza A. qizi"), [citizen(1, "Каримова Дилноза Алишер қизи")])
    assert (result.rule, result.confidence, result.flags) == (Q1, 1.0, ())


def test_a_slip_with_the_same_father_is_closer_than_an_equal_name_with_another_one() -> None:
    citizens = [citizen(1, "Каримова Дилноза Ботир қизи"), citizen(2, "Каримива Дилноза Алишер қизи")]
    result = match(lead("Karimova Dilnoza Alisher qizi"), citizens)
    assert (result.citizen_id, result.confidence, result.flags) == (2, 0.94, (CHECK,))


def test_first_names_are_compared_in_any_alphabet() -> None:
    citizens = [citizen(1, "Ҳасанова Шаҳноза", A, added=D1)]
    assert match(lead("shaxnoza", A), citizens).rule == Q2A
    assert match(lead("ШАҲНОЗА"), citizens).rule == Q2B


def test_a_first_name_is_never_compared_with_a_surname() -> None:
    """Karim the client and Mr Karim the citizen: the official order is surname first."""
    citizens = [citizen(1, "Карим Ботир", A, course=MASSAJ, added=D1, voucher=D1)]
    assert not match(lead("Karim", A, courses=[MASSAJ]), citizens).is_found
    assert match(lead("Botir", A, courses=[MASSAJ]), citizens).rule == Q2A


def test_a_lonely_surname_finds_nobody() -> None:
    citizens = [citizen(1, "Каримова Дилноза", A, course=MASSAJ, added=D1, voucher=D1)]
    assert not match(lead("Karimova", A, courses=[MASSAJ]), citizens).is_found


# --- several people -----------------------------------------------------------------------------------

FULL_NAME = "Karimova Dilnoza"


@pytest.mark.parametrize(
    ("citizens", "chosen", "others", "flags"),
    [
        pytest.param(
            [citizen(1, "Каримова Дилноза Алишер қизи", B), citizen(2, "Каримова Дилноза Ботир қизи", C)],
            1, 1, (MULTIPLE,), id="namesakes",
        ),
        pytest.param(
            [citizen(1, "Каримова Дилноза", B), citizen(2, "Каримова Дилноза Ботир қизи", C)],
            1, 1, (MULTIPLE,), id="a missing patronymic is not an equal one",
        ),
        pytest.param(
            [citizen(1, "Каримова Дилноза Алишер қизи", B), citizen(2, "Каримова Дилноза Ботир қизи", A)],
            2, 1, (), id="one of them has the phone",
        ),
        pytest.param(
            [citizen(1, "Каримова Дилноза Ботир қизи", B), citizen(2, "Каримова Дилноза Ботир қизи", C)],
            1, 0, (), id="applied twice, same patronymic",
        ),
        pytest.param(
            [citizen(1, "Каримова Дилноза", B), citizen(2, "Дилноза Каримова", B, C)],
            1, 0, (), id="applied twice, common phone",
        ),
        pytest.param(
            [
                citizen(1, "Каримова Дилноза", B),
                citizen(2, "Каримова Дилноза Ботир қизи", C),
                citizen(3, "Каримова Дилноза Ботир қизи", B),
            ],
            1, 0, (), id="applied three times, linked through the third row",
        ),
        pytest.param(
            [
                citizen(1, "Каримова Дилноза Ботир қизи", B),
                citizen(2, "Каримова Дилноза Ботир қизи", A),
                citizen(3, "Каримова Дилноза Алишер қизи", C),
            ],
            2, 1, (), id="a namesake and somebody who applied twice and has the phone",
        ),
    ],
)  # fmt: skip
def test_namesakes_of_a_full_name(
    citizens: list[Candidate], chosen: int, others: int, flags: tuple[MatchFlag, ...]
) -> None:
    for order in permutations(citizens):
        result = match(lead(FULL_NAME, A), order)
        assert (result.rule, result.citizen_id, result.flags) == (Q1, chosen, flags)
        assert result.detail["others"] == others


def test_a_patronymic_singles_out_one_namesake() -> None:
    citizens = [citizen(1, "Каримова Дилноза", B), citizen(2, "Каримова Дилноза Ботир қизи", C)]
    result = match(lead("Karimova Dilnoza Botirovna"), citizens)
    assert (result.citizen_id, result.flags, result.detail["others"]) == (2, (), 1)
    citizens.append(citizen(3, "Каримова Дилноза Ботир қизи", A))  # the same daughter of Botir once more
    result = match(lead("Karimova Dilnoza Botirovna"), citizens)
    assert (result.citizen_id, result.flags, result.detail["others"]) == (2, (), 1)


def test_a_phone_and_a_patronymic_that_disagree_do_not_settle_the_choice() -> None:
    citizens = [citizen(1, "Каримова Дилноза Ботир қизи", B), citizen(2, "Каримова Дилноза", A)]
    result = match(lead("Karimova Dilnoza Botir qizi", A), citizens)
    assert (result.citizen_id, result.flags) == (2, (MULTIPLE,))


def test_equally_similar_names_get_both_flags() -> None:
    citizens = [citizen(1, "Каримева Дилноза"), citizen(2, "Карамива Дилноза")]
    result = match(lead("Karimiva Dilnoza"), citizens)
    assert (result.citizen_id, result.flags) == (1, (CHECK, MULTIPLE))


def test_somebody_who_applied_twice_is_still_the_only_one_with_the_first_name() -> None:
    twice = [
        citizen(1, "Каримова Дилноза Алишер қизи", B, added=D1),
        citizen(2, "Каримова Дилноза Алишер қизи", C, added=D1 + DAY),
    ]
    result = match(lead("Dilnoza", A), twice)
    assert (result.rule, result.citizen_id, result.flags) == (Q2B, 2, (CHECK,))
    assert not match(lead("Dilnoza", A), [*twice, citizen(3, "Каримова Дилноза", added=D1)]).is_found


def test_earlier_namesakes_do_not_disturb_q2b() -> None:
    citizens = [citizen(1, "Раҳимова Дилноза", added=D1 - DAY), citizen(2, "Каримова Дилноза", added=D1)]
    result = match(lead("Dilnoza"), citizens)
    assert (result.rule, result.citizen_id) == (Q2B, 2)


def test_two_people_with_the_name_and_the_phone_are_marked() -> None:
    citizens = [
        citizen(1, "Раҳимова Дилноза", A, added=D1),
        citizen(2, "Каримова Дилноза", A, added=D1 + DAY),
    ]
    result = match(lead("Dilnoza", A), citizens)
    assert (result.rule, result.citizen_id, result.flags) == (Q2A, 2, (MULTIPLE,))


def test_several_people_on_the_course_are_marked() -> None:
    people = [
        citizen(1, "Раҳимова Дилноза", A, course=MASSAJ, voucher=D2),
        citizen(2, "Каримова Дилноза", B, course=MASSAJ, voucher=D2),
    ]
    first_name = match(lead("Dilnoza", A, courses=[MASSAJ]), people)
    assert (first_name.rule, first_name.citizen_id, first_name.flags) == (Q3, 1, (MULTIPLE,))
    full_name = match(lead("Umarova Dilnoza", courses=[MASSAJ]), people)
    assert (full_name.rule, full_name.citizen_id, full_name.flags) == (Q3, 1, (CHECK, MULTIPLE))
    once_more = [people[0], citizen(3, "Раҳимова Дилноза", A, course=MASSAJ, voucher=D1)]
    assert match(lead("Dilnoza", courses=[MASSAJ]), once_more).flags == (CHECK,)


# --- a first name alone -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("written", "official", "flags"),
    [
        ("Dilnoza", "Каримова Дилноза", ()),
        ("Dilnozaxon", "Каримова Дилноза", (CHECK,)),
        ("Dilnoza", "Каримова Дилнозахон", (CHECK,)),
        ("Umid jon", "Каримов Умид", (CHECK,)),
        ("Dilniza", "Каримова Дилноза", (CHECK,)),  # one wrong letter
        ("Qodir", "Каримов Кадыр", (CHECK,)),  # Russian spelling
        ("Dilfuza", "Каримова Дилноза", None),  # Q1-taqiq: only the phone is common
        ("Nodira", "Каримов Нодир", None),
        ("Hasan", "Каримов Ҳусан", None),
    ],
)
def test_q2a_forgives_what_q1_forgives(
    written: str, official: str, flags: tuple[MatchFlag, ...] | None
) -> None:
    result = match(lead(written, A), [citizen(1, official, A, added=D1)])
    assert (result.is_found, result.rule, result.flags) == (
        (flags is not None, Q2A if flags is not None else None, flags or ())
    )
    assert not match(lead(written, A), [citizen(1, official, A, added=D1 - DAY)]).is_found


def test_q2a_prefers_the_equal_first_name() -> None:
    citizens = [
        citizen(1, "Каримова Дилнозахон", A, added=D1 + DAY),
        citizen(2, "Раҳимова Дилноза", A, added=D1),
    ]
    result = match(lead("Dilnoza", A), citizens)
    assert (result.rule, result.citizen_id, result.flags) == (Q2A, 2, ())
    assert not match(lead("Dilnozabek", A), citizens, check_threshold=0.95).is_found


def test_an_ending_does_not_help_without_the_phone() -> None:
    citizens = [citizen(1, "Каримова Дилноза", B, course=MASSAJ, added=D1, voucher=D1)]
    assert not match(lead("Dilnozaxon", A, courses=[MASSAJ]), citizens).is_found


def test_a_first_name_alone_asks_to_check_unless_the_phone_agrees() -> None:
    citizens = [citizen(1, "Каримова Дилноза", B, course=MASSAJ, added=D1 - DAY, voucher=D2)]
    assert match(lead("Dilnoza", A, courses=[MASSAJ]), citizens).flags == (CHECK,)
    assert match(lead("Dilnoza", courses=[MASSAJ]), citizens).flags == (CHECK,)
    same_phone = match(lead("Dilnoza", B, courses=[MASSAJ]), citizens)
    assert (same_phone.rule, same_phone.flags) == (Q3, ())
    assert "similarity" not in same_phone.detail
    assert match(lead("Umarova Dilnoza", B, courses=[MASSAJ]), citizens).flags == (CHECK,)


# --- choice among equally good citizens ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("better", "worse"),
    [
        pytest.param(
            citizen(9, "Каримова Дилноза", A, course=SMM),
            citizen(1, "Каримова Дилноза Алишер қизи", B, course=MASSAJ, added=D1),
            id="phone before patronymic, course, date and id",
        ),
        pytest.param(
            citizen(9, "Каримова Дилноза Алишер қизи", course=SMM),
            citizen(1, "Каримова Дилноза", course=MASSAJ, added=D1),
            id="patronymic before course, date and id",
        ),
        pytest.param(
            citizen(9, "Каримова Дилноза", course=MASSAJ),
            citizen(1, "Каримова Дилноза", course=SMM, added=D1),
            id="course before date and id",
        ),
        pytest.param(
            citizen(9, "Каримова Дилноза", added=D1),
            citizen(1, "Каримова Дилноза", added=D1 - DAY),
            id="the latest before the lowest id",
        ),
        pytest.param(
            citizen(9, "Каримова Дилноза", added=date(2020, 1, 1)),
            citizen(1, "Каримова Дилноза"),
            id="any date before an unknown one",
        ),
        pytest.param(
            citizen(1, "Каримова Дилноза", added=D1), citizen(9, "Каримова Дилноза", added=D1), id="lowest id"
        ),
    ],
)
def test_choice_among_equal_names(better: Candidate, worse: Candidate) -> None:
    subject = lead("Karimova Dilnoza Alisher qizi", A, courses=[MASSAJ])
    assert match(subject, [better, worse]).citizen_id == better.id
    assert match(subject, [worse, better]).citizen_id == better.id


# --- settings -----------------------------------------------------------------------------------------


def test_dates_come_from_the_settings() -> None:
    old = citizen(1, "Каримова Дилноза", course=MASSAJ, added=date(2026, 3, 1), voucher=date(2026, 3, 5))
    subject = lead("Dilnoza", courses=[MASSAJ])
    assert not match(subject, [old]).is_found
    assert match(subject, [old], added_since=date(2026, 3, 1)).rule == Q2B
    assert match(subject, [old], voucher_since=date(2026, 3, 5)).rule == Q3


def test_q3_can_be_switched_off() -> None:
    citizens = [citizen(1, "Каримова Дилноза", course=MASSAJ, voucher=D2)]
    for name in ("Dilnoza", "Rahimova Dilnoza"):
        subject = lead(name, courses=[MASSAJ])
        assert match(subject, citizens).rule == Q3
        assert not match(subject, citizens, q3_enabled=False).is_found


def test_other_institutions_are_invisible_unless_switched_on() -> None:
    """Not even as competitors: a stranger elsewhere must not make our Dilnoza ambiguous."""
    citizens = [
        citizen(1, "Раҳимова Дилноза", A, course=MASSAJ, added=D1, voucher=D1, ours=False),
        citizen(2, "Каримова Дилноза", B, course=MASSAJ, added=D1, voucher=D1),
    ]
    result = match(lead("Dilnoza", A, courses=[MASSAJ]), citizens)
    assert (result.rule, result.citizen_id) == (Q2B, 2)
    result = match(lead("Dilnoza", A, courses=[MASSAJ]), citizens, all_institutions=True)
    assert (result.rule, result.citizen_id) == (Q2A, 1)


# --- nobody to compare --------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["Karimova Dilnoza", "Dilnoza"])
def test_empty_voucher_list(name: str) -> None:
    result = match(lead(name, A, courses=[MASSAJ]), [])
    assert (result.is_found, result.rule, result.citizen_id, result.confidence) == (False, None, None, None)
    assert (result.flags, result.detail) == ((), {"reason": "not_listed"})


def test_nameless_people_never_match_each_other() -> None:
    nameless = citizen(1, "—", A, course=MASSAJ, added=D1, voucher=D1)
    result = match(lead("", A, courses=[MASSAJ]), [nameless])
    assert (result.is_found, result.flags, result.detail) == (False, (NO_NAME,), {"reason": "no_name"})
    assert not match(lead("Dilnoza", A, courses=[MASSAJ]), [nameless]).is_found


# --- explanations -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("subject", "rule", "detail"),
    [
        (lead("Karimova Dilnoza", A), Q1, {"others": 0, "phone": True, "similarity": 1.0}),
        (lead("Karimiva Dilnoza", B), Q1, {"others": 0, "phone": False, "similarity": ONE_SLIP}),
        (lead("Dilnoza", A), Q2A, {"others": 0, "phone": True, "date": "added_since"}),
        (lead("Dilnoza"), Q2B, {"others": 0, "phone": False, "date": "added_since"}),
        (
            lead("Umarova Dilnoza", A, courses=[MASSAJ]),
            Q3,
            {"others": 0, "phone": True, "similarity": 0.0, "date": "voucher_since"},
        ),
    ],
)
def test_a_match_explains_itself(subject: Subject, rule: MatchRule, detail: dict[str, Any]) -> None:
    result = match(subject, [citizen(1, "Каримова Дилноза", A, course=MASSAJ, added=D1, voucher=D1)])
    assert (result.rule, result.detail) == (rule, detail)


@pytest.mark.parametrize(
    ("subject", "detail"),
    [
        (lead("Dilnoza"), {"reason": NotFoundReason.SEVERAL_PEOPLE}),
        (lead("Malika", A), {"reason": NotFoundReason.NOT_RECENT}),
        (lead("Nodira", A), {"reason": NotFoundReason.ONLY_PHONE}),
        (lead("Karimova Nodira", A), {"reason": NotFoundReason.ONLY_PHONE}),
        (lead("Karimova Nodira"), {"reason": NotFoundReason.NOT_LISTED}),
        (lead("Umarova Dilnoza"), {"reason": NotFoundReason.NOT_LISTED}),
        (lead("Umarova Malika"), {"reason": NotFoundReason.NOT_LISTED}),
        (lead("Nodira", C), {"reason": NotFoundReason.NOT_LISTED}),
    ],
)
def test_a_refusal_explains_itself(subject: Subject, detail: dict[str, Any]) -> None:
    citizens = [
        citizen(1, "Каримова Дилноза", B, added=D1),
        citizen(2, "Раҳимова Дилноза", added=D1),
        citizen(3, "Каримова Малика", A, added=D1 - DAY),
    ]
    assert match(subject, citizens).detail == detail


def test_a_refusal_shows_how_close_the_nearest_full_name_was() -> None:
    near_miss = name_similarity(
        parse_name("Karimiva Dilnoza Alisher qizi"), parse_name("Karimova Dilnoza Botir qizi")
    )
    result = match(lead("Karimiva Dilnoza Alisher qizi"), [citizen(1, "Каримова Дилноза Ботир қизи")])
    assert result.detail == {"reason": "not_listed", "similarity": round(near_miss, 4)}


# --- the whole list -----------------------------------------------------------------------------------


def _crowd(rng: random.Random, size: int) -> list[Candidate]:
    """Few names and many people: namesakes, repeated applications and missing values everywhere."""
    return [
        citizen(
            i,
            to_cyrillic(f"{rng.choice(SURNAMES[:6])} {_first_name(rng)}{_patronymic(rng)}"),
            phone(rng.randrange(40)),
            course=rng.choice([MASSAJ, BUXGALTERIYA, SMM, None]),
            added=rng.choice([D1 - DAY, D1, D1 + DAY, None]),
            voucher=rng.choice([D2 - DAY, D2, D2 + DAY, None]),
            ours=rng.random() < 0.9,
        )
        for i in range(1, size + 1)
    ]


def _visitors(rng: random.Random, size: int) -> list[Subject]:
    return [
        lead(
            rng.choice(["", rng.choice(SURNAMES[:7]) + " "]) + _first_name(rng) + _patronymic(rng),
            phone(rng.randrange(60)),
            courses=rng.sample([MASSAJ, BUXGALTERIYA, SMM], rng.randrange(3)),
            id=i,
        )
        for i in range(1, size + 1)
    ]


def _first_name(rng: random.Random) -> str:
    return rng.choice(MALE[:5]) if rng.random() < 0.7 else rng.choice(MALE)


def _patronymic(rng: random.Random) -> str:
    return f" {rng.choice(MALE[:3])} o'g'li" if rng.random() < 0.5 else ""


def test_the_order_of_the_voucher_list_does_not_matter() -> None:
    rng = random.Random(1)
    citizens, visitors = _crowd(rng, 200), _visitors(rng, 300)
    matcher = Matcher(citizens, MatchingSettings())
    expected = [matcher.match(visitor) for visitor in visitors]
    assert {result.rule for result in expected} == {Q1, Q2A, Q2B, Q3, None}
    for _ in range(5):
        rng.shuffle(citizens)
        matcher = Matcher(citizens, MatchingSettings())
        assert [matcher.match(visitor) for visitor in visitors] == expected


@pytest.mark.parametrize(
    ("written", "official"),
    [
        ("Karimiva Dilnoza", "Каримова Дилноза"),  # a wrong letter
        ("Dilnoza Karimva", "Каримова Дилноза"),  # a missing letter
        ("Karimoiva Dilnoza", "Каримова Дилноза"),  # an extra letter
        ("Dilnzoa Karimova", "Каримова Дилноза"),  # two swapped letters
        ("Karimov Dilnoza", "Каримова Дилноза"),
        ("Dilnozaxon Karimova", "Каримова Дилноза"),
        ("Karimov Alijon", "Каримов Али"),  # an ending after three letters
        ("Umidjon Karimov", "Каримов Умид"),  # an ending that melts into the name: "umijun"
        ("Kurbanov Umid", "Қурбонов Умид"),
        ("Atabek Gasanov", "Ҳасанов Отабек"),  # both words in Russian spelling
    ],
)
def test_the_index_leads_to_every_kind_of_alike_name(written: str, official: str) -> None:
    """The search only compares names that share a form; `name_similarity` promises what alike names share."""
    likeness = round(name_similarity(parse_name(written), parse_name(official)), 4)
    assert MatchingSettings().check_threshold <= likeness < MatchingSettings().exact_threshold
    result = match(lead(written), [citizen(1, official)])
    assert (result.rule, result.confidence, result.flags) == (Q1, likeness, (CHECK,))


def test_the_index_overlooks_nobody() -> None:
    """Comparing with everybody must give the same answers."""
    pairs = random.Random(1).sample(build_pairs(), 300)
    citizens = [citizen(i, pair.official) for i, pair in enumerate(pairs, 1)]
    matcher = Matcher(citizens, MatchingSettings(check_threshold=0.85, q3_enabled=False))
    for pair in pairs:
        subject = lead(pair.written)
        likeness = {c.id: round(name_similarity(subject.name, c.name), 4) for c in citizens}
        best = max(likeness.values())
        result = matcher.match(subject)
        assert result.confidence == (best if best >= 0.85 else None), pair.written
        if result.citizen_id:
            assert likeness[result.citizen_id] == best


# --- version and thresholds ---------------------------------------------------------------------------


def test_the_rules_version_follows_the_settings() -> None:
    version = rules_version(MatchingSettings())
    assert version == rules_version(MatchingSettings())
    changes: list[dict[str, Any]] = [
        {"added_since": D1 + DAY},
        {"voucher_since": D2 + DAY},
        {"q3_enabled": False},
        {"q3_only_incomplete": True},
        {"all_institutions": True},
        {"exact_threshold": 0.96},
        {"check_threshold": 0.87},
    ]
    assert {next(iter(change)) for change in changes} == set(MatchingSettings.model_fields)
    versions = {rules_version(MatchingSettings(**change)) for change in changes}
    assert len(versions | {version}) == len(changes) + 1
    assert all(v.startswith(f"{ENGINE_VERSION}-") and len(v) <= 64 for v in versions)


def test_the_default_thresholds_are_the_best_choice() -> None:
    """The reasoning of docs/KORSATKICHLAR.md; when this fails, print the tables again and choose anew."""
    pairs = build_pairs()
    assert len(pairs) == 3000
    settings = MatchingSettings()
    chosen = evaluate(pairs, settings.exact_threshold, settings.check_threshold)
    others = [evaluate(pairs, exact, check) for exact, check in GRID]
    assert chosen.f1 == max(quality.f1 for quality in others)
    assert chosen.unmarked_precision == max(quality.unmarked_precision for quality in others) > 0.98
    assert chosen.recall > 0.85
