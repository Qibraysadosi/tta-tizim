"""The default dictionaries: both the loading rules and the data itself, because the owner sees that data."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

import pytest
from sqlalchemy import String, delete, select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.seed import SeedReport, ensure_defaults, read_seed
from app.models import Course, District, Organization, Source
from app.models.enums import SourceCode

DICTIONARIES = ("districts", "courses", "sources", "organizations")
NOTHING_ADDED = SeedReport(districts=0, courses=0, sources=0, organizations=0)

GENERIC = " (tuman ko'rsatilmagan)"
# Districts and district-level cities by region, in display order; the source is named in docs/LUGATLAR.md.
UNITS_BY_REGION = {
    "Toshkent shahri": 12,
    "Toshkent viloyati": 22,
    "Andijon viloyati": 16,
    "Buxoro viloyati": 13,
    "Farg'ona viloyati": 19,
    "Jizzax viloyati": 13,
    "Namangan viloyati": 12,
    "Navoiy viloyati": 11,
    "Qashqadaryo viloyati": 16,
    "Qoraqalpog'iston Respublikasi": 17,
    "Samarqand viloyati": 16,
    "Sirdaryo viloyati": 11,
    "Surxondaryo viloyati": 15,
    "Xorazm viloyati": 13,
}


def simple_form(text: str) -> str:
    """Lower case without apostrophes and punctuation: "M.Ulug'bek" -> "m ulugbek"."""
    return " ".join(re.sub(r"\W+", " ", re.sub(r"['ʻʼ‘’`]", "", text.lower())).split())


def spellings(row: dict[str, Any]) -> list[str]:
    """Every text by which the entry can be recognised."""
    return [row["name"], *([row["name_cyr"]] if "name_cyr" in row else []), *row["aliases"]]


def find(dictionary: str, text: str) -> str | None:
    """Code of the entry that has this spelling."""
    codes = {simple_form(s): row["code"] for row in read_seed(dictionary) for s in spellings(row)}
    return codes.get(simple_form(text))


def snapshot(db: Session) -> dict[str, list[tuple[Any, ...]]]:
    """All stored columns of all dictionary rows."""
    tables = [Base.metadata.tables[name] for name in DICTIONARIES]
    return {t.name: [tuple(row) for row in db.execute(select(t).order_by(t.c.id))] for t in tables}


# --- loading ---


def test_empty_database_gets_every_dictionary(db: Session) -> None:
    assert ensure_defaults(db) == SeedReport(districts=220, courses=9, sources=5, organizations=1)
    qibray = db.scalars(select(District).where(District.code == "toshkent-v-qibray")).one()
    assert (qibray.name, qibray.name_cyr, qibray.region) == ("Qibray", "Қибрай", "Toshkent viloyati")
    assert qibray.is_active
    assert "Кибрай" in qibray.aliases
    assert set(db.scalars(select(Source.code))) == set(SourceCode)


def test_second_run_changes_nothing(db: Session) -> None:
    ensure_defaults(db)
    before = snapshot(db)
    assert ensure_defaults(db) == NOTHING_ADDED
    assert snapshot(db) == before


def test_owner_edits_survive(db: Session) -> None:
    ensure_defaults(db)
    course = db.scalars(select(Course).where(Course.code == "smm")).one()
    course.name, course.aliases, course.is_active = "SMM va target", ["target"], False
    district = db.scalars(select(District).where(District.code == "toshkent-sh-sirgali")).one()
    district.name, district.aliases, district.sort_order = "Sergeli", [], 1
    source = db.scalars(select(Source).where(Source.code == SourceCode.META_FORM)).one()
    source.name = "Reklama formasi"
    centre = db.scalars(select(Organization)).one()
    centre.name, centre.aliases = "Toshkent ta'lim akademiyasi NTM", ["Akademiya"]
    db.flush()
    before = snapshot(db)

    assert ensure_defaults(db) == NOTHING_ADDED
    assert snapshot(db) == before


def test_only_missing_rows_are_added(db: Session) -> None:
    ensure_defaults(db)
    db.execute(delete(District).where(District.code == "toshkent-v-qibray"))
    db.execute(delete(Source).where(Source.code == SourceCode.SITE))
    assert ensure_defaults(db) == SeedReport(districts=1, courses=0, sources=1, organizations=0)


def test_course_entered_by_hand_is_not_duplicated(db: Session) -> None:
    db.add(Course(code="qolda-1", name="Massaj"))
    db.flush()
    assert ensure_defaults(db).courses == 8
    assert db.scalars(select(Course.code).where(Course.name == "Massaj")).all() == ["qolda-1"]


def test_completely_renamed_organisation_stays_the_only_one(db: Session) -> None:
    ensure_defaults(db)
    centre = db.scalars(select(Organization)).one()
    centre.name, centre.short_name = "Yangi nom", "YN"
    db.flush()
    assert ensure_defaults(db) == NOTHING_ADDED


def test_commit_is_left_to_the_caller(db: Session) -> None:
    ensure_defaults(db)
    db.rollback()
    assert db.scalars(select(District.id)).all() == []


# --- data ---


@pytest.mark.parametrize("dictionary", ["districts", "courses", "sources"])
def test_codes_are_unique_slugs(dictionary: str) -> None:
    codes = [row["code"] for row in read_seed(dictionary)]
    assert len(set(codes)) == len(codes)
    assert [code for code in codes if not re.fullmatch(r"[a-z0-9]+([-_][a-z0-9]+)*", code)] == []


@pytest.mark.parametrize("dictionary", DICTIONARIES)
def test_rows_are_complete_and_fit_the_columns(dictionary: str) -> None:
    """SQLite ignores column lengths, so a too long value would fail only on the PostgreSQL server."""
    columns = Base.metadata.tables[dictionary].c
    required = {column.name for column in columns} - {"id", "is_active", "created_at"}
    for row in read_seed(dictionary):
        assert set(row) == required
        for field, value in row.items():
            assert value or field == "aliases", (row, field)
            kind = columns[field].type
            if isinstance(kind, String) and kind.length is not None:
                assert len(value) <= kind.length, (row, field)


@pytest.mark.parametrize("dictionary", ["districts", "courses"])
def test_every_spelling_belongs_to_one_entry(dictionary: str) -> None:
    """Also catches a spelling that is listed twice inside the same entry."""
    seen = Counter(simple_form(text) for row in read_seed(dictionary) for text in spellings(row))
    assert [form for form, times in seen.items() if times > 1] == []


@pytest.mark.parametrize("dictionary", ["districts", "courses", "organizations"])
def test_letters_are_what_they_look_like(dictionary: str) -> None:
    """A Latin "o" in a Cyrillic word or a curly apostrophe looks right on the screen but breaks searching."""
    for row in read_seed(dictionary):
        for text in spellings(row):
            assert not re.search(r"[ʻʼ‘’`]", text), text
            for word in text.split():
                assert not (re.search(r"[A-Za-z]", word) and re.search(r"[\u0400-\u04FF]", word)), text


def test_all_regions_in_order_with_all_their_units() -> None:
    rows = read_seed("districts")
    assert Counter(row["region"] for row in rows if GENERIC not in row["name"]) == UNITS_BY_REGION
    # The generic entry closes each region: Tashkent city, Tashkent region, then the others alphabetically.
    assert [row["name"] for row in rows if GENERIC in row["name"]] == [r + GENERIC for r in UNITS_BY_REGION]
    others = list(UNITS_BY_REGION)[2:]
    assert others == sorted(others)
    order = [row["sort_order"] for row in rows]
    assert order == sorted(set(order))


def test_tashkent_city() -> None:
    names = [row["name"] for row in read_seed("districts") if row["region"] == "Toshkent shahri"]
    assert names == [
        "Bektemir",
        "Chilonzor",
        "Mirobod",
        "Mirzo Ulug'bek",
        "Olmazor",
        "Shayxontohur",
        "Sirg'ali",
        "Uchtepa",
        "Yakkasaroy",
        "Yangihayot",
        "Yashnobod",
        "Yunusobod",
        "Toshkent shahri (tuman ko'rsatilmagan)",
    ]


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("Юнусабад", "toshkent-sh-yunusobod"),
        ("Shayhontohur", "toshkent-sh-shayxontohur"),
        ("Шайхантахур", "toshkent-sh-shayxontohur"),
        ("M.Ulugbek", "toshkent-sh-mirzo-ulugbek"),
        ("Мирзо-Улугбек", "toshkent-sh-mirzo-ulugbek"),
        ("Sergeli", "toshkent-sh-sirgali"),
        ("Sobir Rahimov", "toshkent-sh-olmazor"),
        ("Bostonliq", "toshkent-v-bostonliq"),
        ("Бостанлык", "toshkent-v-bostonliq"),
        ("Кибрай", "toshkent-v-qibray"),
        # A bare name shared with the region says nothing about the district.
        ("Toshkent", "toshkent-shahri"),
        ("Toshkent tumani", "toshkent-v-toshkent-tumani"),
        ("samarqand", "samarqand-viloyati"),
        ("Самарканд", "samarqand-viloyati"),
        ("Samarqand shahri", "samarqand-samarqand-shahri"),
        ("Samarqand tumani", "samarqand-samarqand-tumani"),
        ("Sirdaryo", "sirdaryo-viloyati"),
        # A bare name shared by a city and a district is the district: that is what the lead card asks for.
        ("Bekobod", "toshkent-v-bekobod"),
        ("Bekobod shahri", "toshkent-v-bekobod-shahri"),
        ("Qarshi", "qashqadaryo-qarshi"),
        ("г. Карши", "qashqadaryo-qarshi-shahri"),
        # Two districts inside Namangan city are counted as the city.
        ("Davlatobod", "namangan-namangan-shahri"),
        # The country is not a district, although one district is named after it.
        ("O'zbekiston", None),
        ("O'zbekiston tumani", "fargona-ozbekiston-tumani"),
    ],
)
def test_district_spellings(text: str, code: str | None) -> None:
    assert find("districts", text) == code


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("бухгалтерия", "buxgalteriya"),
        ("1C", "buxgalteriya"),
        ("kompyuter", "kompyuter-savodxonligi"),
        ("komp savodxonlik", "kompyuter-savodxonligi"),
        ("массаж", "massaj"),
        ("vizajist", "vizaj"),
        ("makiyaj", "vizaj"),
        # One course by the owner's rule (TZ 4.4).
        ("videomontaj", "videomontaj"),
        ("mobilografiya", "videomontaj"),
        ("montaj", "videomontaj"),
        ("СММ", "smm"),
        ("bichish-tikish", "tikuvchilik"),
        ("elektrik", "elektromontyor"),
        ("elektr montaj", "elektromontyor"),
        ("oshpaz", "pazandachilik"),
        ("ingliz tili", None),
    ],
)
def test_course_spellings(text: str, code: str | None) -> None:
    assert find("courses", text) == code


def test_courses_and_the_training_centre() -> None:
    assert [row["name"] for row in read_seed("courses")] == [
        "Buxgalteriya",
        "Kompyuter savodxonligi",
        "Massaj",
        "Vizaj",
        "Videomontaj va mobilografiya",
        "SMM",
        "Tikuvchilik",
        "Elektromontyor",
        "Pazandachilik",
    ]
    (centre,) = read_seed("organizations")
    assert (centre["name"], centre["short_name"]) == ("Toshkent ta'lim akademiyasi", "TTA")
    assert {"Тошкент таълим академияси", "Toshkent ta'lim akademiyasi NTM"} <= set(centre["aliases"])
