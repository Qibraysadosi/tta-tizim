"""Phone cleaning (TZ 4.4, appendix B). All numbers belong to the non-existent +998 00 range."""

from __future__ import annotations

import random
import re
import sys

import pytest

from app.services.normalize import PhoneValue, format_phone, mask_phone, normalize_phone, split_phones

A = "+998001112233"
B = "+998001112244"
C = "+998001112255"

TZ_TABLE_B: list[tuple[str | None, list[str | None]]] = [
    ("00 111 22 33", [A]),
    ("998001112233", [A]),
    ("+998 (00) 111-22-33", [A]),
    ("00.111.22.33", [A]),
    ("p:+998001112255", [C]),
    ("00 111 22 33, 00 111 22 44", [A, B]),
    ("0011122", [None]),
    ("99800111223344", [None]),
    ("", []),
    (None, []),
]

# Phone fields of the three sample cards of appendix A.
TZ_SAMPLES_A: list[tuple[str, list[str | None]]] = [
    ("00 111 22 33", [A]),
    ("+998(00)111-22-44", [B]),
    ("JASUR | p:+998001112255", [C]),
    ("998001112266, 00.111.22.77", ["+998001112266", "+998001112277"]),
]

ONE_NUMBER = [
    "001112233",
    "+998001112233",
    "+998 00 111 22 33",
    "+998-00-111-22-33",
    "998 00 1112233",
    "998(00)1112233",
    "(00) 111-22-33",
    "(+998) 00 111 22 33",
    "00-111-22-33",
    "00 1112233",
    "0 0 1 1 1 2 2 3 3",
    "  00 111 22 33  ",
    "00 111 22 33.",
    # A plus sign in front of the number without the country code.
    "+00 111 22 33",
    # Two spaces inside one number do not split it.
    "+998  00 111 22 33",
    "00  111  22  33",
    # What phones and office programs put into copied numbers.
    "+998\u00a000\u00a0111\u00a022\u00a033",
    "+998\u202f00 111\u201122\u201133",
    "\u202a+998 00 111 22 33\u202c",
    "00 111\u201322\u201333",
    "００１１１２２３３",
    # The letter O instead of a zero, Latin and Cyrillic.
    "O0 111 22 33",
    "0О 111 22 33",
    "OO 111 22 33",
    "+998 oo 111 22 33",
    "998ОО1112233",
    # Words and emoji around the number.
    "tel: 00 111 22 33",
    "Tel.00-111-22-33",
    "тел.: +998 00 111 22 33",
    "00 111 22 33 (Telegram)",
    "00 111 22 33 dan keyin 17:00",
    "2-raqam 00 111 22 33",
    "📞 00 111 22 33 📱",
    "00 111 22 33 Dilnoza opa",
    "O'ktam 00 111 22 33",
    "00 111 22 33 O‘g‘iloy",
    "00 111 22 33O'tkir",
    "Karimov O. 00 111 22 33",
    "Otabek 00 111 22 33",
    "p:001112233",
    "P: 00 111 22 33",
    "+998 | 00 111 22 33",
    "+998+998001112233",
    # The same number twice.
    "00 111 22 33, +998001112233",
    "00 111 22 33 / 001112233",
]

SEVERAL_NUMBERS: list[tuple[str, list[str | None]]] = [
    ("00 111 22 33 / 00 111 22 44", [A, B]),
    ("00 111 22 33/00 111 22 44", [A, B]),
    ("00 111 22 33; 00 111 22 44", [A, B]),
    ("00 111 22 33 | 00 111 22 44", [A, B]),
    ("00 111 22 33\n00 111 22 44", [A, B]),
    ("00 111 22 33\t00 111 22 44", [A, B]),
    ("00 111 22 33   00 111 22 44", [A, B]),
    ("00 111 22 33 00 111 22 44", [A, B]),
    ("001112233 001112244", [A, B]),
    ("998001112233 998001112244", [A, B]),
    ("998 00 111 22 33 00 111 22 44", [A, B]),
    ("+998001112233+998001112244", [A, B]),
    ("+998 00 111 22 33 +998 00 111 22 44", [A, B]),
    ("00 111 22 33 - 00 111 22 44", [A, B]),
    ("00 111 22 33 va 00 111 22 44", [A, B]),
    ("00 111 22 33 (eri 00 111 22 44)", [A, B]),
    ("p:+998001112233 p:+998001112244", [A, B]),
    ("00 111 22 44, 00 111 22 33, 00 111 22 55, 00 111 22 33", [B, A, C]),
    # A broken number next to a good one is kept.
    ("00 111 22 33, 0011122", [A, None]),
    ("0011122, 00 111 22 33", [None, A]),
    ("00 111 22 33 va 00 111 22", [A, None]),
    # A year or a time next to a good number is not a broken number.
    ("00 111 22 33, 1998", [A]),
    ("1998 / 00 111 22 33", [A]),
]

BROKEN_NUMBERS = [
    "00111223",
    "0011122334",
    "00 111 22 33 4",
    "9980011122",
    "99800111223",
    "9980011122334",
    "998998001112233",
    "8 00 111 22 33",
    "+7 000 111 22 33",
    "+1 000 111 2233",
    "00111223300111",
    "001112233001112244",
    "00 111 22 3з",
    "00l1l2233",
    "123",
    "9.98001E+11",
    # The country code is there, so three digits are missing: this is not the number 99 800 11 22.
    "+998001122",
    "+998 00 11 22",
    "998 00 11 22",
    "(998) 00 11 22",
]

NO_NUMBERS = ["   ", "yo'q", "-", "—", "nomalum", "+", "()", "p:", ",;/|", "📞", "тел.", "\n\n", "nan"]


def numbers(raw: str | float | None) -> list[str | None]:
    return [phone.e164 for phone in split_phones(raw)]


@pytest.mark.parametrize(("raw", "expected"), TZ_TABLE_B)
def test_tz_appendix_b(raw: str | None, expected: list[str | None]) -> None:
    assert numbers(raw) == expected


@pytest.mark.parametrize(("raw", "expected"), TZ_SAMPLES_A)
def test_tz_appendix_a(raw: str, expected: list[str | None]) -> None:
    assert numbers(raw) == expected


@pytest.mark.parametrize("raw", ONE_NUMBER)
def test_one_number_in_any_spelling(raw: str) -> None:
    assert numbers(raw) == [A]


@pytest.mark.parametrize(("raw", "expected"), SEVERAL_NUMBERS)
def test_several_numbers_keep_their_order(raw: str, expected: list[str | None]) -> None:
    assert numbers(raw) == expected


@pytest.mark.parametrize("raw", BROKEN_NUMBERS)
def test_wrong_length_is_invalid_and_kept_as_typed(raw: str) -> None:
    assert split_phones(raw) == [PhoneValue(raw, None)]
    assert not split_phones(raw)[0].is_valid


@pytest.mark.parametrize("raw", NO_NUMBERS)
def test_text_without_digits_has_no_phones(raw: str) -> None:
    assert split_phones(raw) == []


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (998001112233.0, [A]),
        (998001112233, [A]),
        ("998001112233.0", [A]),
        (" 001112233.0 ", [A]),
        (101112233.0, ["+998101112233"]),  # not 00 like the others: Excel drops zeros at the front
        (1112233.0, [None]),
        (12.5, [None]),
        (float("nan"), []),
        (float("inf"), []),
        (sys.float_info.max, [None]),
    ],
)
def test_numbers_from_spreadsheets(raw: str | float, expected: list[str | None]) -> None:
    assert numbers(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("p:+998001112255", ["+998001112255"]),
        ("00 111 22 33 (Telegram)", ["00 111 22 33"]),
        ("(00) 111-22-33.", ["(00) 111-22-33"]),
        ("tel \u00a000 111 22 33", ["00 111 22 33"]),
        ("tel: 00 111 22 33, 0011122 ", ["00 111 22 33", "0011122"]),
        ("tel: 0011122", ["tel: 0011122"]),
        ("00 111 22 33 00 111 22 44", ["00 111 22 33", "00 111 22 44"]),
    ],
)
def test_raw_form_is_the_typed_number_without_its_surroundings(raw: str, expected: list[str]) -> None:
    assert [phone.raw for phone in split_phones(raw)] == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("00 111 22 33", A),
        ("+998 (00) 111-22-33", A),
        ("٠٠١١١٢٢٣٣", A),
        ("+998 00 11 22", None),
        ("00 111 22", None),
        ("", None),
    ],
)
def test_normalize_one_number(raw: str, expected: str | None) -> None:
    assert normalize_phone(raw) == expected


def test_formatted_and_masked_forms() -> None:
    assert format_phone(A) == "+998 00 111 22 33"
    assert mask_phone(A) == "+998 00 *** ** 33"


def test_random_text_never_fails_and_gives_only_canonical_numbers() -> None:
    rng = random.Random(4417)
    alphabet = "0123456789" * 6 + "+998 ()-.,;/|:pPоoO\n\t  " * 3 + "абвabc'ʻ📞\u00a0\u200b٣９\U0001d7d7"
    for _ in range(5_000):
        raw = "".join(rng.choices(alphabet, k=rng.randrange(40)))
        found = split_phones(raw)
        assert all(phone.e164 is None or re.fullmatch(r"\+998[0-9]{9}", phone.e164) for phone in found), raw
        assert len({phone.e164 or phone.raw for phone in found}) == len(found), raw
        if any(char in "0123456789" for char in raw):
            assert found, raw


@pytest.mark.parametrize("raw", ["0" * 100_000, "00 " * 40_000, "00 111 22 33," * 8_000, "+" * 50_000 + "1"])
def test_very_long_text(raw: str) -> None:
    assert len(split_phones(raw)) == 1
