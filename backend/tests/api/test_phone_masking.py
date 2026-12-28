"""Phone numbers inside texts, for people who may not see them (TZ 4.11).

The texts of cards are written by people and bots in every possible way. The rule that matters is the last
test: after masking, our own parser must not find a number any more.
"""

from __future__ import annotations

import re

import pytest

from app.services.lead_queries import hide_phones
from app.services.normalize import split_phones
from tests.leads.cards import (
    SAMPLE_META,
    SAMPLE_SHORT,
    SAMPLE_SITE,
    SAMPLE_UNTIDY,
    CardCase,
    built_cases,
)


@pytest.mark.parametrize(
    ("text", "hidden"),
    [
        ("+998001112233", "+99800*****33"),
        ("+998 00 111-22-33", "+998 00 ***-**-33"),
        ("+998(00)111-22-44", "+998(00)***-**-44"),
        ("00 111 22 33", "00 *** ** 33"),
        ("00.111.22.77", "00.***.**.77"),
        ("001112233 ga yozing", "00*****33 ga yozing"),
        ("p:+998001112255", "p:+99800*****55"),
        ("0 0 1 1 1 2 2 3 3", "0 0 * * * * * 3 3"),
        ("OO 111 22 33", "OO *** ** 33"),  # the letter O for a zero
        ("9O 111 22 3З", "9O *** *2 3З"),  # the last sign is the letter Z: a number of eight digits
        ("111-22-33", "11*-**-33"),  # without the code of the operator
        (
            "\u202a+998\u00a000\u00a0111\u00a022\u00a033\u202c",
            "\u202a+998\u00a000\u00a0***\u00a0**\u00a033\u202c",
        ),
        ("00\u200b111\u200b22\u200b33", "00\u200b***\u200b**\u200b33"),
        ("00–111–22–33", "00–***–**–33"),
        ("00\ufeff111\ufeff22\ufeff33", "00\ufeff***\ufeff**\ufeff33"),
        ("00,111,22,33", "00,***,**,33"),
        ("+998, 00, 111, 22, 33", "+998, 00, ***, **, 33"),
        ("00\\111\\22\\33", "00\\***\\**\\33"),
        ("0️⃣0️⃣1️⃣1️⃣1️⃣2️⃣2️⃣3️⃣3️⃣", "0️⃣0️⃣*️⃣*️⃣*️⃣*️⃣*️⃣3️⃣3️⃣"),
        ("00 111 22 33, 00 111 22 44", "00 *** ** 33, 00 *** ** 44"),
        ("00 111 22 33/00 111 22 44", "00 *** ** **/** *** ** 44"),  # nothing tells the numbers apart
        ("00 111 22 33\n24", "00 *** ** **\n24"),
        ("12345678901234", "12**********34"),  # may be a personal identification number
    ],
)
def test_numbers(text: str, hidden: str) -> None:
    assert hide_phones(text) == hidden


@pytest.mark.parametrize(
    "text",
    [
        "",
        "2 marta qildim, ko'tarmadi",
        "25.12.2026 da keladi",
        "25.12.2026 10:30 da, 26.12.2026 da ham",
        "10:30, 25.12 da",
        "Yoshi: 24, 3 ta farzandi bor",
        "Olimov o'zi keladi, O'ktam bilan",
        "Yunusobod 19-mavze, 45-uy",
        "1990-yil",
        "zo'ooooooooor",
    ],
)
def test_other_texts_stay_as_they_are(text: str) -> None:
    assert hide_phones(text) == text


def test_date_next_to_a_number() -> None:
    assert hide_phones("25.12.2026 00 111 22 33") == "25.12.2026 00 *** ** 33"
    assert hide_phones("00 111 22 33 25.12.2026") == "00 *** ** ** **.**.**26"


CASES = [
    *(
        CardCase(f"sample-{i}", text)
        for i, text in enumerate((SAMPLE_META, SAMPLE_SITE, SAMPLE_UNTIDY, SAMPLE_SHORT))
    ),
    *built_cases(),
]


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.id)
def test_no_number_of_a_card_can_be_read(case: CardCase) -> None:
    hidden = hide_phones(case.text)
    assert len(hidden) == len(case.text)
    assert not any(number.is_valid for line in hidden.splitlines() for number in split_phones(line))
    assert re.sub(r"[\d*]", "", hidden) == re.sub(r"[\d*]", "", case.text)  # only digits were touched
