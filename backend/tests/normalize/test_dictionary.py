"""Courses and districts as people type them -> entries of the real dictionaries (TZ 4.4)."""

from __future__ import annotations

import random
import unicodedata
from typing import Any

import pytest
from sintetik import catalog
from sintetik.people import FEMALE, MALE, SURNAMES
from sqlalchemy.orm import Session

from app.db.seed import ensure_defaults, read_seed
from app.models import Course, District
from app.services.dictionaries import GENERIC_MARK, load_dictionaries
from app.services.normalize import COURSE_NOISE, DISTRICT_NOISE, DictEntry, DictionaryIndex, DictMatch

DISTRICT_ROWS, COURSE_ROWS = read_seed("districts"), read_seed("courses")
# The same construction as in `load_dictionaries`, with the row number as id.
DISTRICTS = DictionaryIndex(
    (
        DictEntry(i, row["name"], (row["name_cyr"], *row["aliases"]), is_fallback=GENERIC_MARK in row["name"])
        for i, row in enumerate(DISTRICT_ROWS)
    ),
    noise=DISTRICT_NOISE,
)
COURSES = DictionaryIndex(
    (DictEntry(i, row["name"], tuple(row["aliases"])) for i, row in enumerate(COURSE_ROWS)),
    noise=COURSE_NOISE,
    strict=True,
)

DISTRICT_VALUES: dict[str, list[str]] = {
    # the sample cards of TZ appendix A
    "toshkent-sh-yunusobod": [
        "Yunusobod",
        "yunusobod t",
        "yunusabad",
        "YUNUSOBOD TUMANI",
        "Юнусобод тумани",
        "Юнусабадский район",
        "Yunusobod-13",
        "Yunusoboddan",
        "Yunusobodlikman",
        "Toshkent shahri Yunusobod tumani",
        "Toshkent sh., Yunusobod t.",
    ],
    "toshkent-v-qibray": [
        "Qibray",
        "qibray tumani",
        "Кибрай",
        "Қибрай т.",
        "Toshkent viloyati Qibray tumani",
        "Toshkent vil. Qibray",
        "Qibrayda yashayman",
    ],
    "toshkent-sh-chilonzor": [
        "chilonzor t",
        "Chilonzor",
        "Chilanzor",
        "Чиланзар",
        "Сhilonzor",
        "Chilonzordan",
        "Chilonzordanman",
        "Chilonzor 9-kvartal",
        "г. Ташкент, Чиланзарский район",
        "Toshkent shahar, Chilonzor tumani, 5-uy",
        "Toshkentning Chilonzor tumani",
    ],
    # the other districts of Tashkent
    "toshkent-sh-bektemir": ["Bektemir", "bektemir tum.", "Бектемир", "Bek temir", "Bektimir"],
    "toshkent-sh-mirobod": ["Mirobod", "mirabad", "Миробод", "Мирабад", "Mirobot tumani"],
    "toshkent-sh-mirzo-ulugbek": [
        "Mirzo Ulug'bek",
        "Mirzo Ulugʻbek tumani",
        "mirzo ulugbek",
        "Mirzo-Ulugbek",
        "M.Ulug'bek",
        "M. Ulugbek t.",
        "Мирзо Улуғбек",
        "Мирза-Улугбекский район",
        "Mirzo Ulug‘bekdan",
    ],
    "toshkent-sh-olmazor": ["Olmazor", "olmazor t", "Almazar", "Алмазар", "Olmozor", "Sobir Rahimov"],
    "toshkent-sh-shayxontohur": [
        "Shayxontohur",
        "shayhontohur",
        "Shayxontoxur tumani",
        "Шайхонтоҳур",
        "Шайхантахур",
        "Shayxantohir",
        "ŞAYXONTOHUR",
    ],
    "toshkent-sh-sirgali": [
        "Sergeli",
        "Sirg'ali",
        "Сергели",
        "sergeli tumani",
        "Sergili",
        "Men Sergelidanman",
    ],
    "toshkent-sh-uchtepa": ["Uchtepa", "Uch tepa", "Учтепа", "uchtepa tumani", "Uchtepalik"],
    "toshkent-sh-yakkasaroy": ["Yakkasaroy", "yakkasaroy t", "Яккасарай", "Yakka saroy", "Yakkasaray"],
    "toshkent-sh-yangihayot": ["Yangihayot", "yangi hayot", "Янгиҳаёт", "Янгихаёт", "Yangi xayot tumanidan"],
    "toshkent-sh-yashnobod": ["Yashnobod", "yashnabad", "Яшнобод", "Яшнабад", "Yashnobod tumani", "Hamza"],
    # the region around the city
    "toshkent-v-zangiota": ["Zangiota", "zangi ota", "Зангиата", "Zangiota tumani, Eshonguzar"],
    "toshkent-v-ortachirchiq": ["O'rtachirchiq", "urta chirchiq", "Уртачирчик", "Oʻrta Chirchiq tumani"],
    "toshkent-v-yuqorichirchiq": ["Yuqorichirchiq", "yuqori chirchiq", "Юқори Чирчиқ"],
    "toshkent-v-quyichirchiq": ["Quyichirchiq", "quyi chirchiqdan"],
    "toshkent-v-chirchiq": ["Chirchiq", "chirchiq shahri", "Чирчик", "Chirchik"],
    "toshkent-v-bostonliq": ["Bo'stonliq", "bostonliq", "Бостанлык", "G'azalkent"],
    "toshkent-v-toshkent-tumani": [
        "Toshkent tumani",
        "Ташкентский район",
        "Toshkent viloyati Toshkent tumani",
    ],
    "toshkent-v-bekobod": ["Bekobod", "Bekobod tumani", "Toshkent viloyati Bekobod"],
    "toshkent-v-bekobod-shahri": ["Bekobod shahri", "bekobod sh", "г. Бекабад"],
    "toshkent-v-yangiyol": ["Yangiyo'l", "Yangi yo'l tumani", "Янгиюль"],
    "toshkent-v-yangiyol-shahri": ["Yangiyo'l shahri", "yangiyul shahar", "Янгийўл шаҳри"],
    # generic entries: only the region or the city is known
    "toshkent-shahri": ["Toshkent", "Ташкент", "Toshkent shahri", "Tashkent", "toshkent sh.", "Toshkentdan"],
    "toshkent-viloyati": ["Toshkent viloyati", "Toshkent vil", "Ташкентская область"],
    "samarqand-viloyati": ["Samarqand", "Samarkand", "Самарқанд вилояти", "samarqand vil."],
    "fargona-viloyati": ["Farg'ona", "Fergana", "Фарғона вилояти", "Fargona"],
    "xorazm-viloyati": ["Xorazm", "Хоразм", "Horazm viloyati"],
    # and the specific entries of the same regions
    "samarqand-samarqand-shahri": [
        "Samarqand shahri",
        "Самарқанд шаҳри",
        "Samarqand viloyati Samarqand shahri",
    ],
    "samarqand-samarqand-tumani": ["Samarqand tumani"],
    "samarqand-urgut": ["Urgut", "Samarqand Urgut", "Samarqand viloyati, Urgut tumani"],
    "fargona-qoqon": ["Qo'qon", "Kokand", "Қўқон шаҳри", "Farg'ona viloyati Qo'qon shahri"],
    "andijon-asaka": ["Asaka", "Асака", "Andijon Asaka"],
    "buxoro-gijduvon": ["G'ijduvon", "Buxoro, G'ijduvon"],
    "xorazm-xiva": ["Xiva", "Hiva", "Хива", "Xorazm viloyati Xiva tumani"],
    "qashqadaryo-qarshi": ["Qarshi", "Karshi", "Қарши"],
}

UNKNOWN_DISTRICTS = [
    None,
    "",
    "-",
    "💐",
    "shahar",
    "tuman",
    "Toshmatov",
    "bilmayman",
    "Moskva",
    "Rossiya",
    "Istanbul",
    "Mirzo",
    "Qo'yliq",
    "Bahora",
    "张伟",
    # two different districts: no guesses
    "Chilonzor yoki Yunusobod",
    "Chilonzor, Sergeli",
    "Samarqand, Buxoro",
]

COURSE_VALUES: list[tuple[str | None, list[str], list[str]]] = [
    # TZ: the sample cards of appendix A, the examples of 2.1 and 4.4
    ("Buxgalteriya", ["buxgalteriya"], []),
    ("komp savodxonlik", ["kompyuter-savodxonligi"], []),
    ("massaj, vizaj", ["massaj", "vizaj"], []),
    ("kompyuter", ["kompyuter-savodxonligi"], []),
    ("videomontaj", ["videomontaj"], []),
    ("mobilografiya", ["videomontaj"], []),
    ("montaj", ["videomontaj"], []),
    # alphabets, capitals, spelling
    ("МАССАЖ", ["massaj"], []),
    ("Бухгалтерия ҳисоби", ["buxgalteriya"], []),
    ("buhgalteriya", ["buxgalteriya"], []),
    ("buxgalterya", ["buxgalteriya"], []),
    ("Masssaj", ["massaj"], []),
    ("massazh", ["massaj"], []),
    ("vizaj.", ["vizaj"], []),
    ("kampyuter savodhonligi", ["kompyuter-savodxonligi"], []),
    ("Компьютерная грамотность", ["kompyuter-savodxonligi"], []),
    ("vidyomontaj", ["videomontaj"], []),
    ("СММ", ["smm"], []),
    ("S.M.M", ["smm"], []),
    ("1C", ["buxgalteriya"], []),
    ("1С бухгалтерия", ["buxgalteriya"], []),
    ("Электрик", ["elektromontyor"], []),
    ("повар", ["pazandachilik"], []),
    # filler words
    ("massaj kursi", ["massaj"], []),
    ("massaj kursiga yozilmoqchiman", ["massaj"], []),
    ("Assalomu alaykum, massaj kursi bormi?", ["massaj"], []),
    ("SMM kurslariga qatnashmoqchiman", ["smm"], []),
    ("Kompyuterni o'rganmoqchiman", ["kompyuter-savodxonligi"], []),
    ("bepul kompyuter kurslari", ["kompyuter-savodxonligi"], []),
    ("Tikuvchilik bo'yicha mutaxassis", ["tikuvchilik"], []),
    ("Buxgalteriya 1C (noldan)", ["buxgalteriya"], []),
    ("massaj 3 oylik", ["massaj"], []),
    ("1. Vizaj", ["vizaj"], []),
    ("хочу на массаж", ["massaj"], []),
    ("kursga yozilmoqchiman", [], []),
    ("kurs", [], []),
    # case endings
    ("massajga", ["massaj"], []),
    ("SMMni", ["smm"], []),
    ("kompyuter savodxonligiga", ["kompyuter-savodxonligi"], []),
    ("tikuvchilikka", ["tikuvchilik"], []),
    ("massajchilik", ["massaj"], []),
    # several courses
    ("Massaj / Vizaj / SMM", ["massaj", "vizaj", "smm"], []),
    ("Massaj Vizaj SMM", ["massaj", "vizaj", "smm"], []),
    ("massaj va vizaj", ["massaj", "vizaj"], []),
    ("массаж и визаж", ["massaj", "vizaj"], []),
    ("massaj bilan vizaj", ["massaj", "vizaj"], []),
    ("SMM yoki videomontaj", ["smm", "videomontaj"], []),
    ("oshpazlik; tikuvchilik", ["pazandachilik", "tikuvchilik"], []),
    ("vizaj\nmassaj", ["vizaj", "massaj"], []),
    ("massaj+smm", ["massaj", "smm"], []),
    ("montaj, videomontaj, mobilografiya", ["videomontaj"], []),
    # names that contain a separator are one course
    ("Videomontaj va mobilografiya", ["videomontaj"], []),
    ("tikish va bichish", ["tikuvchilik"], []),
    ("SMM va target", ["smm"], []),
    # courses that the centre does not teach
    ("Kompyuter grafikasi", [], ["Kompyuter grafikasi"]),
    ("Grafik  dizayn", [], ["Grafik dizayn"]),
    ("Ingliz tili", [], ["Ingliz tili"]),
    ("elektr payvandchi", [], ["elektr payvandchi"]),
    ("Haydovchilik", [], ["Haydovchilik"]),
    ("dasturlash", [], ["dasturlash"]),
    ("hammasi", [], ["hammasi"]),
    ("massaj va ingliz tili", ["massaj"], ["ingliz tili"]),
    ("Kompyuter, SMM, Grafik dizayn", ["kompyuter-savodxonligi", "smm"], ["Grafik dizayn"]),
    ("boshqa: kompyuter savodxonligi", ["kompyuter-savodxonligi"], []),
    # nothing at all
    (None, [], []),
    ("", [], []),
    (" , ; ", [], []),
    ("💐", [], []),
    ("张伟", [], []),
]


def district(raw: str | None) -> str | None:
    found = DISTRICTS.find(raw)
    return None if found is None else str(DISTRICT_ROWS[found]["code"])


def courses(raw: str | None) -> tuple[list[str], list[str]]:
    match = COURSES.find_all(raw)
    return [str(COURSE_ROWS[i]["code"]) for i in match.ids], list(match.unknown)


@pytest.mark.parametrize(
    ("raw", "code"), [(raw, code) for code, spellings in DISTRICT_VALUES.items() for raw in spellings]
)
def test_districts(raw: str, code: str) -> None:
    assert district(raw) == code


@pytest.mark.parametrize("raw", UNKNOWN_DISTRICTS)
def test_uncertain_districts_stay_unknown(raw: str | None) -> None:
    assert district(raw) is None


@pytest.mark.parametrize(("raw", "codes", "unknown"), COURSE_VALUES)
def test_courses(raw: str | None, codes: list[str], unknown: list[str]) -> None:
    assert courses(raw) == (codes, unknown)


@pytest.mark.parametrize("row", DISTRICT_ROWS, ids=lambda row: str(row["code"]))
def test_every_spelling_of_a_district_leads_to_it(row: dict[str, Any]) -> None:
    for spelling in (row["name"], row["name_cyr"], *row["aliases"]):
        for text in (spelling, spelling.upper(), spelling.lower(), f" {spelling}."):
            assert district(text) == row["code"], text


@pytest.mark.parametrize("row", COURSE_ROWS, ids=lambda row: str(row["code"]))
def test_every_spelling_of_a_course_leads_to_it(row: dict[str, Any]) -> None:
    for spelling in (row["name"], *row["aliases"]):
        for text in (spelling, spelling.upper(), spelling.lower(), f"{spelling} kursi"):
            assert courses(text) == ([row["code"]], []), text


@pytest.mark.parametrize("course", catalog.COURSES, ids=lambda course: str(course.name))
def test_every_course_spelling_of_the_synthetic_catalog(course: catalog.CourseInfo) -> None:
    codes = [row["code"] for row in COURSE_ROWS if row["name"] == course.name]
    assert len(codes) == 1
    for spelling in (course.name, course.direction, course.ad_name, *course.spellings):
        assert courses(spelling) == (codes, []), spelling


@pytest.mark.parametrize("info", catalog.DISTRICTS, ids=lambda info: str(info.name))
def test_every_district_spelling_of_the_synthetic_catalog(info: catalog.DistrictInfo) -> None:
    expected = district(info.name)
    assert expected is not None
    for spelling in (info.cyrillic, *info.spellings):
        assert district(spelling) == expected, spelling


def test_names_of_people_are_not_courses_and_rarely_districts() -> None:
    """The card parser looks for a district in "Malika Chilonzor": a name must not look like one."""
    names = {*FEMALE, *MALE, *SURNAMES, *(f"{surname}a" for surname in SURNAMES)}
    assert {name for name in names if courses(name)[0]} == set()
    assert {name for name in names if district(name)} == {"Ulug'bek"}


def test_database_rows_give_the_same_answers(db: Session) -> None:
    ensure_defaults(db)
    loaded = load_dictionaries(db)
    for code, spellings in DISTRICT_VALUES.items():
        for raw in spellings:
            row = db.get(District, loaded.districts.find(raw))
            assert row is not None
            assert row.code == code
    for value, codes, unknown in COURSE_VALUES:
        match = loaded.courses.find_all(value)
        rows = [db.get(Course, i) for i in match.ids]
        assert [row.code for row in rows if row] == codes
        assert list(match.unknown) == unknown


# --- rules of the index on a small dictionary ---

SMALL = [
    DictEntry(1, "Kogon tumani", ("Kogon", "Yangi obod")),
    DictEntry(2, "Kogon shahri", ("Obod",)),
    DictEntry(3, "Buxoro viloyati (tuman ko'rsatilmagan)", ("Buxoro",), is_fallback=True),
    DictEntry(4, "Navoiy", ("Guliston",)),
    DictEntry(5, "Karmana", ("Guliston",)),
]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Kogon", 1),
        ("Kogon shahri", 2),
        ("Kogon shahar", 1),  # not a spelling of the second entry, and "kogon" alone belongs to the first
        ("Buxoro", 3),
        ("Buxoro Navoiy", 4),
        ("Buxoro, Kogon shahri", 2),
        ("yangi obod", 1),  # the longest spelling wins over "obod"
        ("men obodda", 2),
        ("Navoiy Navoiy", 4),
        ("Guliston", None),  # two entries share it
        ("Navoiy Karmana", None),
        ("5", None),
    ],
)
def test_choice_between_entries(raw: str, expected: int | None) -> None:
    assert DictionaryIndex(SMALL, noise=DISTRICT_NOISE).find(raw) == expected


@pytest.mark.parametrize(
    ("raw", "strict", "expected"),
    [
        ("Kompyuter grafikasi", True, DictMatch((), ("Kompyuter grafikasi",))),
        ("Kompyuter grafikasi", False, DictMatch((1,), ())),
        ("kompyuter kursi", True, DictMatch((1,), ())),
        ("kompyuter video", True, DictMatch((1, 2), ())),
        ("dizayn, kompyuter", True, DictMatch((1,), ("dizayn",))),
        ("dizayn ofis dasturlari", True, DictMatch((1,), ())),
        ("dizayn, dizayn", True, DictMatch((), ("dizayn", "dizayn"))),
    ],
)
def test_strict_index_does_not_swallow_other_courses(raw: str, strict: bool, expected: DictMatch) -> None:
    entries = [DictEntry(1, "Kompyuter", ("Ofis dasturlari",)), DictEntry(2, "Video")]
    assert DictionaryIndex(entries, noise=COURSE_NOISE, strict=strict).find_all(raw) == expected


def test_empty_dictionary_knows_nothing() -> None:
    index = DictionaryIndex([])
    assert index.find("Massaj") is None
    assert index.find_all("Massaj, SMM") == DictMatch((), ("Massaj", "SMM"))
    assert DictionaryIndex([DictEntry(1, "—")]).find("—") is None


def test_random_unicode_never_fails() -> None:
    rng = random.Random(1709)
    words = ["massaj", "Чилонзор", "va", ",", "tuman", "kursi", "Toshkent", "\n"]
    for _ in range(2_000):
        chars = [chr(rng.choice((rng.randrange(0x500), rng.randrange(0x110000)))) for _ in range(8)]
        noise = "".join(char for char in chars if unicodedata.category(char) != "Cs")
        raw = " ".join(rng.choices([*words, noise], k=5))
        match = COURSES.find_all(raw)
        assert len(set(match.ids)) == len(match.ids)
        assert all(part.strip() for part in match.unknown)
        assert DISTRICTS.find(raw) in {None, *range(len(DISTRICT_ROWS))}


def test_very_long_text() -> None:
    raw = "bilmayman qaysi kurs " * 5_000
    assert COURSES.find_all(raw).ids == ()
    assert DISTRICTS.find(raw + "Chilonzor") == DISTRICTS.find("Chilonzor")
