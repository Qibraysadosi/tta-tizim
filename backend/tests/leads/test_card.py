"""The lead card parser: many layouts in, the same fields out."""

from __future__ import annotations

import time
from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError
from sintetik import catalog
from sintetik.world import WorldConfig, build_world

from app.models.enums import ParseState, SourceCode
from app.services.leads_card import (
    DEFAULT_FORMATS,
    CardFormats,
    CardLayout,
    ParsedCard,
    guess_source,
    may_be_card,
    parse_card,
    place_words,
)
from app.services.normalize import COURSE_NOISE, DISTRICT_NOISE, DictEntry, DictionaryIndex, fold_word
from tests.leads.cards import (
    SAMPLE_META,
    SAMPLE_SHORT,
    SAMPLE_SITE,
    SAMPLE_UNTIDY,
    CardCase,
    built_cases,
)

PHONE = "+998001112233"
OTHER_PHONE = "+998001112244"

SAMPLES = [
    CardCase("sample/meta", SAMPLE_META),
    CardCase(
        "sample/site",
        SAMPLE_SITE,
        name="Жасур",
        phones=("+998001112244", "+998001112255"),
        age=31,
        district="Qibray",
        course="komp savodxonlik",
    ),
    CardCase(
        "sample/untidy",
        SAMPLE_UNTIDY,
        name="malika",
        phones=("+998001112266", "+998001112277"),
        age=16,
        district="chilonzor t",
        course="massaj, vizaj",
    ),
]
CASES = [*SAMPLES, *built_cases()]


def numbers(card: ParsedCard) -> tuple[str, ...]:
    return tuple(phone.e164 or phone.raw for phone in card.phones)


def fields(card: ParsedCard) -> dict[str, Any]:
    """Only what was found."""
    found = {
        "name": card.raw_name,
        "phones": numbers(card),
        "age": card.age,
        "district": card.raw_district,
        "course": card.raw_course,
    }
    return {key: value for key, value in found.items() if value}


def test_enough_different_cards() -> None:
    assert len({case.text for case in CASES}) == len(CASES) >= 40


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.id)
def test_same_person_in_every_layout(case: CardCase) -> None:
    card = parse_card(case.text)
    assert (card.raw_name or None, numbers(card), card.age, card.raw_district, card.raw_course) == (
        case.name,
        case.phones,
        case.age,
        case.district,
        case.course,
    )
    assert card.state == ParseState.OK


# --- single fields --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Ism: Dilnoza\nFamiliya: Karimova\nOtasining ismi: Alisher qizi", "Karimova Dilnoza Alisher qizi"),
        ("Ism, familiya: Karimova Dilnoza", "Karimova Dilnoza"),
        ("Ism-sharifi: Karimova Dilnoza", "Karimova Dilnoza"),
        ("Mijoz ismi: O'g'iloy", "O'g'iloy"),
        ("Ism: Lola (onasi Karima)", "Lola"),
        ("Ism: Lola 00 111 22 33", "Lola"),
        ("Ism: Lola, 24 yosh, Qibray", "Lola"),
        ("Ism: Raqamova Kursiya", "Raqamova Kursiya"),  # begins like a label, but is a name
        ("Ism: yo'q", ""),
        ("Ism: 12345", ""),
        ("𝐈𝐬𝐦: 𝐋𝐨𝐥𝐚", "Lola"),
        ("Ism:\u00a0Lo\u200bla\u00a0", "Lola"),
        ("Ism: O´ktam", "O'ktam"),  # an acute accent in place of the apostrophe
        ("<b>Ism:</b> <i>Lola</i><br/>", "Lola"),  # a bot that forgot to switch the formatting on
    ],
)
def test_name(text: str, expected: str) -> None:
    assert parse_card(f"{text}\nKurs: massaj").raw_name == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Tel: 00 111 22 33\nTel: 00 111 22 44", (PHONE, OTHER_PHONE)),
        ("Tel: 001112233 / 00-111-22-44", (PHONE, OTHER_PHONE)),
        ("00–111–22–33", (PHONE,)),  # typographic dashes
        ("Tel: 00 111 22 33\nRaqami: +998 (00) 111 22 33", (PHONE,)),
        ("Tel: 00 111 22", ("00 111 22",)),
        ("Tel: 00 111 22\nQo'shimcha aloqa: 00 111 22 33", ("00 111 22", PHONE)),
        ("Qo'shimcha raqam: 00 111 22 44\nTelefon raqami: 00 111 22 33", (PHONE, OTHER_PHONE)),
        ("Onasining telefoni: 00 111 22 44\nTel: 00 111 22 33", (PHONE, OTHER_PHONE)),
        ("Ism: Lola 00 111 22 33", (PHONE,)),
        ("Tuman: Qibray, tel 00 111 22 33", (PHONE,)),
        ("00 111 22 33", (PHONE,)),
        ("Aloqaga chiqish: 00 111 22 33", (PHONE,)),
        ("WhatsApp: 00 111 22 33", (PHONE,)),  # an unknown label with a real number
        ("ID: 1234567", ()),
        ("Telegram ID: 712345678", ()),  # nine digits like a phone
        ("🆔 User id: 712345678\nTel: 00 111 22 33", (PHONE,)),
        ("Ariza raqami: 1254\nTel: 00 111 22 33", (PHONE,)),
        ("Ariza raqami: 1254", ("1254",)),  # who knows; without any other number a person should look at it
        ("Tel: OO 111 22 33", (PHONE,)),  # its good part is no second phone
        ("Tel: yo'q", ()),
        ("Tel: 7", ()),
        ("Sana: 22.12.2026 10:15:00", ()),
        ("22.12.2026 10:15", ()),
        ("Narxi 1 500 000 so'm", ()),
    ],
)
def test_phones(text: str, expected: tuple[str, ...]) -> None:
    assert numbers(parse_card(f"{text}\nKurs: massaj")) == expected


def test_main_phone_first_and_raw_text_kept() -> None:
    phones = parse_card(SAMPLE_SITE).phones
    assert [(phone.raw, phone.e164) for phone in phones] == [
        ("+998(00)111-22-44", "+998001112244"),
        ("+998001112255", "+998001112255"),
    ]


def test_extra_contact_is_not_the_name() -> None:
    text = "Raqami: 00 111 22 33\nQo'shimcha aloqa: JASUR | p:+998001112244\nTuman: Qibray"
    assert fields(parse_card(text)) == {"phones": (PHONE, OTHER_PHONE), "district": "Qibray"}


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("24", 24),
        ("24 yosh", 24),
        ("24 da", 24),
        ("yoshim 24", 24),
        ("99", 99),
        ("4", None),
        ("124", None),
        ("2002", None),
        ("18-25", None),
        ("yigirma", None),
    ],
)
def test_age(value: str, expected: int | None) -> None:
    assert parse_card(f"Ism: Lola\nYoshi: {value}").age == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Tel: 00 111-22-33/44\nKurs: massaj", None),  # the ending of a second phone
        ("Lola, 00 111-22-33/44, massaj", None),
        ("Lola/001112233/24/massaj", 24),
        ("Lola 001112233/24 yosh", 24),
        ("Lola / 00 111 22 33 / 24 / massaj", 24),
        ("Lola. 00 111 22 33. 24 yosh. Massaj", 24),
    ],
)
def test_number_beside_a_phone(text: str, expected: int | None) -> None:
    card = parse_card(text)
    assert (numbers(card), card.age) == ((PHONE,), expected)


def test_preferred_label_wins_over_the_order_of_lines() -> None:
    card = parse_card("Viloyat: Toshkent\nManzil: Navoiy ko'chasi\nTuman: Qibray\nKasbi: hamshira\nKurs: SMM")
    assert fields(card) == {"district": "Qibray", "course": "SMM"}
    assert parse_card("Tuman: yo'q\nManzil: Qibray").raw_district == "Qibray"


def test_value_may_stand_on_the_next_line_but_a_dash_is_an_answer() -> None:
    card = parse_card("Ism:\nLola\nTuman: -\n00 111 22 33\nKurs -\nmassaj")
    assert fields(card) == {"name": "Lola", "phones": (PHONE,), "course": "massaj"}


def test_label_without_separator_does_not_replace_a_clear_one() -> None:
    card = parse_card("Ism: Lola\nManzil: Qibray, tuman markazi")
    assert card.raw_district == "Qibray"


# --- cards without labels -------------------------------------------------------------------------------

COURSES = DictionaryIndex(
    [
        DictEntry(1, "Massaj", ("massajist",)),
        DictEntry(2, "Vizaj"),
        DictEntry(3, "Kompyuter savodxonligi", ("komp savodxonlik", "kompyuter")),
        DictEntry(4, "Oshpazlik", ("oshpaz",)),
        DictEntry(5, "Tikuvchilik", ("bichish tikish",)),
    ],
    noise=COURSE_NOISE,
    strict=True,
)
DISTRICTS = DictionaryIndex(
    [
        DictEntry(1, "Chilonzor", ("Чиланзар",)),
        DictEntry(2, "Mirzo Ulug'bek", ("Ulug'bek",)),
        DictEntry(3, "Navbahor"),
        DictEntry(4, "Toshkent shahri", ("Toshkent",), is_fallback=True),
        DictEntry(5, "Uchtepa"),
        DictEntry(6, "Shayxontohur"),
        DictEntry(7, "Baxmal"),
    ],
    noise=DISTRICT_NOISE,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (SAMPLE_SHORT, {"name": "Malika", "phones": (PHONE,), "course": "massaj", "district": "Chilonzor"}),
        (
            "👤 Malika\n📞 00 111 22 33\n🎂 20\n📚 kompyuter savodxonligi\n📍 Mirzo Ulug'bek",
            {
                "name": "Malika",
                "phones": (PHONE,),
                "age": 20,
                "course": "kompyuter savodxonligi",
                "district": "Mirzo Ulug'bek",
            },
        ),
        (
            "Малика 20 ёшда 001112233 массаж Чиланзар",
            {"name": "Малика", "phones": (PHONE,), "age": 20, "course": "массаж", "district": "Чиланзар"},
        ),
        (
            "Chilonzor, massaj, 00 111 22 33, Malika Karimova",
            {"name": "Malika Karimova", "phones": (PHONE,), "course": "massaj", "district": "Chilonzor"},
        ),
        (
            "Malika Chilonzor massaj 00 111 22 33 / 00 111 22 44",
            {"name": "Malika", "phones": (PHONE, OTHER_PHONE), "course": "massaj", "district": "Chilonzor"},
        ),
        (
            "Navbahor, 00 111 22 33, massaj, Chilonzor",
            {"name": "Navbahor", "phones": (PHONE,), "course": "massaj", "district": "Chilonzor"},
        ),
        (
            "Malika - 00 111 22 33 - Toshkent shahri, Chilonzor tumani - massaj kursi",
            {
                "name": "Malika",
                "phones": (PHONE,),
                "course": "massaj kursi",
                "district": "Toshkent shahri, Chilonzor tumani",
            },
        ),
        (
            "🆕 Yangi lid keldi!\n@malika_01\nhttps://t.me/malika_01\nMalika\n00 111 22 3\nvizaj",
            {"name": "Malika", "phones": ("00 111 22 3",), "course": "vizaj"},
        ),
        (  # links are no unknown fields, which would make the whole layout doubtful
            "Malika\n00 111 22 33\nvizaj\nhttps://t.me/malika\nhttps://example.com/malika\nhttp://example.com",
            {"name": "Malika", "phones": (PHONE,), "course": "vizaj"},
        ),
        ("Yangi lid: Malika, 00 111 22 33", {"name": "Malika", "phones": (PHONE,)}),
        ("Malika tel: 00 111 22 33 massaj", {"name": "Malika", "phones": (PHONE,), "course": "massaj"}),
        ("massaj 00 111 22 33", {"phones": (PHONE,), "course": "massaj"}),
        ("Malika, 00 111 22 33, ingliz tili", {"name": "Malika", "phones": (PHONE,)}),
        (  # a mistyped phone does not hide the rest of the card
            "Mansur, 99800643433501, uchtepa tumani, oshpaz",
            {
                "name": "Mansur",
                "phones": ("99800643433501",),
                "course": "oshpaz",
                "district": "uchtepa tumani",
            },
        ),
        (
            "📩 Instagram\n👤 joniyev islom\n📞 99800158184549\n📚 massaj\n📍 Chilonzor, 29 yosh",
            {
                "name": "joniyev islom",
                "phones": ("99800158184549",),
                "age": 29,
                "course": "massaj",
                "district": "Chilonzor",
            },
        ),
        (  # a full name and two courses make many words, but no prose
            "Qodirova Shoira Rustam qizi, 00.723.41.55, shayhontohur, bichish tikish, kampyuter savodxonligi",
            {
                "name": "Qodirova Shoira Rustam qizi",
                "phones": ("+998007234155",),
                "course": "bichish tikish, kampyuter savodxonligi",
                "district": "shayhontohur",
            },
        ),
    ],
)
def test_short_cards(text: str, expected: dict[str, Any]) -> None:
    card = place_words(parse_card(text), COURSES, DISTRICTS)
    assert fields(card) == expected
    assert card.state == ParseState.OK


@pytest.mark.parametrize(
    ("number", "expected"),
    [
        ("0011122", ("0011122",)),
        ("00 111 22 33 44", ("00 111 22 33 44",)),  # one pair too many, nobody knows which
        ("998001112233444", ("998001112233444",)),
        ("9980011122334455", ()),
        ("31234567890123", ()),  # fourteen digits without the country code: perhaps a personal number
        ("0000 1111 2222 3333", ()),  # a bank card
    ],
)
def test_wrong_number_in_a_short_card(number: str, expected: tuple[str, ...]) -> None:
    text = f"Malika, {number}, massaj"
    card = parse_card(text)
    assert (numbers(card), card.raw_name) == (expected, "Malika" if expected else "")
    assert may_be_card(text)  # in either case a person can find it


@pytest.mark.parametrize(
    "text",
    [
        "Malika 00 111 22 33 20 yosh massaj",
        "Malika 001112233 20 massaj",
        "Malika 20 001112233 massaj",
        "Malika - 20 - 00 111 22 33 - massaj",
        "Malika - +998 00 111-22-33 - 20 yosh - massaj",
    ],
)
def test_age_beside_the_phone_is_not_a_part_of_it(text: str) -> None:
    card = place_words(parse_card(text), COURSES, DISTRICTS)
    assert fields(card) == {"name": "Malika", "phones": (PHONE,), "age": 20, "course": "massaj"}


@pytest.mark.parametrize(
    ("text", "course"),
    [
        ("massaj, vizaj, 00 111 22 33, Malika", "massaj, vizaj"),
        ("Malika massaj, 00 111 22 33, vizaj", "massaj, vizaj"),
        ("Malika, 00 111 22 33, vizaj, massaj kursi", "vizaj, massaj kursi"),  # the first one is the main one
        ("Malika, 00 111 22 33, massaj, ingliz tili kursi", "massaj, ingliz tili kursi"),
        ("Malika, 00 111 22 33, kompyuter grafikasi kursi", "kompyuter grafikasi kursi"),  # another course
        ("Tel: 00 111 22 33\nMalika\nmassaj, vizaj", "massaj, vizaj"),
        ("Ism: Malika\nTel: 00 111 22 33\nKurs: massaj\nvizaj", "massaj"),  # a label is never doubted
        ("Malika\nTel: 00 111 22 33\nKurs: massaj\nvizaj", "massaj"),
    ],
)
def test_several_courses(text: str, course: str) -> None:
    card = place_words(parse_card(text), COURSES, DISTRICTS)
    assert fields(card) == {"name": "Malika", "phones": (PHONE,), "course": course}


@pytest.mark.parametrize(
    ("phrase", "name", "district"),
    [
        ("Ulug'bek", "Ulug'bek", None),
        ("Karimov Ulug'bek", "Karimov Ulug'bek", None),
        ("Улуғбек Каримов", "Улуғбек Каримов", None),
        ("Karimova Baxmal Vali qizi", "Karimova Baxmal Vali qizi", None),
        ("Mirzo Ulug'bek", "", "Mirzo Ulug'bek"),
        ("Malika Mirzo Ulug'bek", "Malika", "Mirzo Ulug'bek"),
    ],
)
def test_first_names_that_are_districts_too(phrase: str, name: str, district: str | None) -> None:
    card = place_words(parse_card(f"{phrase}, 00 111 22 33, massaj"), COURSES, DISTRICTS)
    assert (card.raw_name, card.raw_district, card.raw_course) == (name, district, "massaj")


@pytest.mark.parametrize(
    ("phrase", "name", "course"),
    [
        ("Malika kompyuter savodxonligi", "Malika", "kompyuter savodxonligi"),
        ("Malika Rahimova komp savodxonlik kursi", "Malika Rahimova", "komp savodxonlik kursi"),
        ("bichish tikish Malika", "Malika", "bichish tikish"),
        ("Malika massaj kursi", "Malika", "massaj kursi"),
        ("kompyuter savodxonligi va massaj", "", "kompyuter savodxonligi va massaj"),
        # Nobody knows this course, so nobody can tell where its name begins.
        ("Malika kompyuter grafikasi kursi", "", "Malika kompyuter grafikasi kursi"),
    ],
)
def test_name_beside_a_course_of_several_words(phrase: str, name: str, course: str) -> None:
    """Such a course is recognised among other words, too, but the name of the person is no part of it."""
    card = place_words(parse_card(f"{phrase}, 00 111 22 33"), COURSES, DISTRICTS)
    assert (card.raw_name, card.raw_course) == (name, course)


@pytest.mark.parametrize(
    ("line", "course"),
    [
        ("bu yerda oddiy gap yozilgan " * 48, None),
        (
            "bu yerda oddiy gap yozilgan " * 10 + "massaj kursi haqida " + "yana gap " * 90,
            "massaj kursi haqida",
        ),
        ("gap " * 200 + "massaj", None),  # nobody reads that far
        ("\n".join(["bu yerda oddiy gap yozilgan"] * 60), None),
        ("a b c d e f g h " * 250, None),
        ("Izoh: " + "bu yerda oddiy gap yozilgan " * 100, None),
        ("\n".join(f"Savol {i}: massaj emas oddiy gap" for i in range(90)), None),
    ],
)
def test_long_free_text_does_not_stop_everybody(line: str, course: str | None) -> None:
    """Imports and bots share one queue. A line of 240 words took 20 seconds, because every part of it was
    looked up in the dictionary."""
    started = time.process_time()
    card = place_words(parse_card(f"Ism: Malika\nTelefon: 00 111 22 33\n{line}"), COURSES, DISTRICTS)
    assert time.process_time() - started < 4  # a tenth of a second at rest
    assert (card.raw_name, numbers(card), card.raw_course) == ("Malika", (PHONE,), course)


@pytest.mark.parametrize(
    ("text", "name", "district"),
    [
        ("Chilonzor Malika massaj 00 111 22 33", "Malika", "Chilonzor"),
        ("00 111 22 33 Chilonzor tumani Malika Karimova massaj", "Malika Karimova", "Chilonzor tumani"),
        ("massaj 00 111 22 33 Malika Chilonzor", "Malika", "Chilonzor"),
        ("001112233 Malika massaj Mirzo Ulug'bek 24", "Malika", "Mirzo Ulug'bek 24"),
        ("Malika 00 111 22 33 massaj Chilonzor 9 kvartal", "Malika", "Chilonzor 9 kvartal"),
    ],
)
def test_name_and_district_side_by_side(text: str, name: str, district: str) -> None:
    """A district is also found inside a longer text: the name must not become a part of it."""
    card = place_words(parse_card(text), COURSES, DISTRICTS)
    assert fields(card) == {"name": name, "phones": (PHONE,), "course": "massaj", "district": district}


@pytest.mark.parametrize(
    ("line", "course", "district"),
    [
        ("Qiziqishi: massaj", "massaj", None),
        ("Xizmat turi: Massaj, vizaj", "Massaj, vizaj", None),
        ("Qayerdan: Chilonzor tumani", None, "Chilonzor tumani"),
        ("Qiziqishi: ingliz tili", None, None),
        ("Qiziqishi: massaj yoki ingliz tili", None, None),  # partly unknown: nothing is guessed
        ("Manba: Massaj", None, None),  # tells about the advert, not about the person
        ("Filial: Chilonzor\nIsh joyi: Uchtepa\nTug'ilgan joyi: Baxmal", None, None),  # nobody lives there
        ("Kurs: vizaj\nReklama: Massaj", "vizaj", None),  # a known label is never doubted
    ],
)
def test_value_that_explains_an_unknown_label(line: str, course: str | None, district: str | None) -> None:
    """A new bot uses a word that is not in the settings. When the dictionaries know what stands behind it,
    nobody has to add it."""
    card = place_words(parse_card(f"Ism: Lola\nTel: 00 111 22 33\n{line}"), COURSES, DISTRICTS)
    assert (card.raw_course, card.raw_district) == (course, district)


@pytest.mark.parametrize(
    ("text", "people"),
    [
        (SAMPLE_META, 1),
        (SAMPLE_SITE, 1),  # the name beside the extra phone is not another lead
        (f"{SAMPLE_META}\n\n{SAMPLE_META}", 1),
        (f"{SAMPLE_META}\n\n{SAMPLE_UNTIDY}", 2),
        ("Lola 00 111 22 33 massaj\nVali 00 111 22 44 vizaj\nHamma keladi", 2),
        ("Lola\n00 111 22 33\n00 111 22 44", 1),
        (f"{SAMPLE_META}\nOperator ismi: Aziza\nMijoz: Lola", 1),  # other labels, other roles
    ],
)
def test_people_in_one_post(text: str, people: int) -> None:
    assert parse_card(text).people == people


def test_words_that_no_dictionary_knows_are_kept() -> None:
    card = place_words(parse_card("Malika, 00 111 22 33, ingliz tili"), COURSES, DISTRICTS)
    assert card.words == ("ingliz tili",)


def test_dictionaries_complete_a_card_that_only_had_a_phone() -> None:
    card = parse_card("00 111 22 33, Mirzo Ulug'bek 2")
    assert card.state == ParseState.PARTIAL
    placed = place_words(card, COURSES, DISTRICTS)
    assert (placed.state, placed.raw_district) == (ParseState.OK, "Mirzo Ulug'bek 2")


def test_whole_synthetic_centre() -> None:
    """Untidy cards of every source: nothing that the generator wrote may be lost or put in a wrong place."""
    courses = DictionaryIndex(
        (DictEntry(i, course.name, course.spellings) for i, course in enumerate(catalog.COURSES, 1)),
        noise=COURSE_NOISE,
        strict=True,
    )
    districts = DictionaryIndex(
        (DictEntry(i, district.name, district.spellings) for i, district in enumerate(catalog.DISTRICTS, 1)),
        noise=DISTRICT_NOISE,
    )
    world = build_world(WorldConfig(end=date(2026, 12, 21), leads=4000, citizens=20, groups=1))
    wrong_phones = 0
    for lead in world.leads:
        card = place_words(parse_card(lead.text), courses, districts)
        person = lead.person
        if person is None:
            assert card == ParsedCard(), lead.text
            continue
        is_known = any(text in lead.text for text in catalog.DISTRICTS[person.district].spellings)
        mentioned = courses.find_all(lead.text.replace(":", ",")).ids  # without the labels in front of them
        assert card.state == ParseState.OK, lead.text
        assert fold_word(person.first) in map(fold_word, card.raw_name.split()), lead.text
        assert card.phones[0].e164 in (f"+998{person.phone}", None), lead.text
        assert card.age in (person.age, None), lead.text
        assert districts.find(card.raw_district) == (person.district + 1 if is_known else None), lead.text
        assert courses.find_all(card.raw_course).ids == mentioned, lead.text
        wrong_phones += card.phones[0].e164 is None
    assert 0 < wrong_phones < len(world.leads) * 0.04  # one of forty is mistyped on purpose


# --- states ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "state"),
    [
        ("Ism: Lola\nTel: 00 111 22 33", ParseState.OK),
        ("Ism: Lola\nKurs: massaj", ParseState.OK),
        ("Tel: 00 111 22 33\nYosh: 20", ParseState.OK),
        ("Ism: Lola", ParseState.PARTIAL),
        ("Tel: 00 111 22", ParseState.PARTIAL),
        ("Kurs: massaj\nTuman: Qibray", ParseState.PARTIAL),
        ("Yoshi 24", ParseState.PARTIAL),
        ("1234567", ParseState.PARTIAL),
        ("Ism:\nTel:", ParseState.UNRECOGNIZED),
        ("Malika Chilonzor", ParseState.UNRECOGNIZED),
        ("Kurs boshlandi", ParseState.UNRECOGNIZED),
        ("Kurs", ParseState.UNRECOGNIZED),
        ("", ParseState.UNRECOGNIZED),
    ],
)
def test_state(text: str, state: ParseState) -> None:
    assert parse_card(text).state == state


ADVERT = """🎓 BEPUL KURSLAR!
Buxgalteriya, massaj va vizaj kurslariga qabul davom etmoqda.
Joylar soni cheklangan, shoshiling, do'stlaringizga ham ulashing.
Manzil: Chilonzor tumani
Telefon: +998 00 111 22 33"""
FREE_TEXT = (
    "Assalomu alaykum, 00 111 22 33 raqamiga telefon qilib yuboringlar, singlim massajga yozilmoqchi edi,"
    " qachon boshlanishini ham aytib qo'ysangiz"
)
NEWS = "Hurmatli hamkasblar! Ertaga soat 10:00 da yig'ilish bo'ladi, hammani kutamiz."
FOREIGN = [
    # text, should somebody look at it
    (ADVERT, True),
    (ADVERT + " Batafsil ma'lumot" * 25, False),
    (FREE_TEXT, True),
    (NEWS, False),
    ("Hisobot 22.12.2026: 15 ta", False),
    ("Kurs narxi 1 500 000 so'm", False),
    ("Kurs narxi 15 000 000 so'm", False),
    (
        "Qodirova Shoira Rustam qizi bilan gaplashdim, 00 111 22 33, ertaga yana telefon qilaman, hozir band",
        True,
    ),
    ("Nom: Lola\nBo'lim: 3-qavat", True),
    ("🆕 YANGI ARIZA", True),
    ("The quick brown fox jumps over the lazy dog", False),
    ("今日は良い天気ですね", False),
    ("👍👍👍", False),
]


@pytest.mark.parametrize(("text", "is_suspect"), FOREIGN)
def test_text_that_is_no_card(text: str, is_suspect: bool) -> None:
    assert parse_card(text) == ParsedCard()
    assert may_be_card(text) == is_suspect


# --- formats and sources --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "author", "source", "label"),
    [
        (SAMPLE_META, None, SourceCode.META_FORM, "meta_forma"),
        (SAMPLE_UNTIDY, None, SourceCode.META_FORM, "meta_forma"),
        ("Исм: Лола\nТелефон рақами: 001112233\nкурс: СММ", None, SourceCode.META_FORM, "meta_forma"),
        (SAMPLE_SITE, None, SourceCode.SITE, "yangi_ariza"),
        ("Янги ариза\nТел: 001112233", None, SourceCode.SITE, "yangi_ariza"),
        ("Ismi: Lola\nRaqami: 001112233\nTuman: Qibray", None, SourceCode.SITE, "yangi_ariza"),
        ("📩 Instagramdan\nMalika\n001112233", None, SourceCode.INSTAGRAM_BOT, "instagram"),
        (SAMPLE_META, "TA Instagram bot", SourceCode.INSTAGRAM_BOT, "meta_forma"),
        (SAMPLE_SHORT, None, SourceCode.OTHER, "short"),
        ("Ism: Lola\nTel: 001112233", "Aziza", SourceCode.OTHER, "labelled"),
    ],
)
def test_source_and_format(text: str, author: str | None, source: SourceCode, label: str) -> None:
    assert guess_source(text, author) == source
    assert parse_card(text).format == label


def test_new_words_and_layouts_need_no_code() -> None:
    text = "TELEMARKETING\nAbonent: Lola\nQurilma: 001112233\nFakultet: Dizayn"
    unknown = parse_card(text)  # nothing is guessed when most labels are strange, but the phone is not lost
    assert (fields(unknown), unknown.state) == ({"phones": (PHONE,)}, ParseState.PARTIAL)

    stored = DEFAULT_FORMATS.model_dump(mode="json")  # as it will lie in the settings
    stored["name"].append("abonent")
    stored["phone"].append("qurilma")
    stored["course"].append("fakultet")
    stored["layouts"].insert(0, {"name": "telemarketing", "source": "manual", "phrases": ["telemarketing"]})
    formats = CardFormats.model_validate(stored)

    card = parse_card(text, formats)
    assert fields(card) == {"name": "Lola", "phones": (PHONE,), "course": "Dizayn"}
    assert card.format == "telemarketing"
    assert guess_source(text, formats=formats) == SourceCode.MANUAL
    assert may_be_card("Telemarketing", formats)


def test_empty_entries_of_the_settings_match_nothing() -> None:
    layout = CardLayout(name="bo'sh", source=SourceCode.SITE, phrases=("", "🔥"), labels=("",))
    formats = CardFormats(name=("", "ism"), layouts=(layout,))
    assert guess_source(SAMPLE_META, formats=formats) == SourceCode.OTHER
    assert parse_card(SAMPLE_META, formats).raw_name == "Dilnoza Karimova"


@pytest.mark.parametrize(
    "text",
    ["a" + "-" * 50_000 + "1", "9" * 50_000, "Ism: " * 20_000, "1 " * 50_000 + "so'm", "tel" + " " * 50_000],
)
def test_hostile_text_is_read_quickly(text: str) -> None:
    started = time.process_time()
    parse_card(f"00 111 22 33\n{text}")
    parse_card(text)
    may_be_card(text)
    assert time.process_time() - started < 5  # a tenth of a second at rest; quadratic work would take minutes


def test_formats_refuse_unknown_settings() -> None:
    with pytest.raises(ValidationError):
        CardFormats.model_validate({"nmae": ["ism"]})
    with pytest.raises(ValidationError):
        CardLayout.model_validate({"name": "", "source": "site"})
