"""Lead cards for the parser tests: the samples of TZ appendix A and a small deterministic builder.

One invented person is written in many ways; every variant must give the same fields. All names are
invented, all phones are from the non-existent +998 00 range.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

# --- TZ appendix A, word for word ---------------------------------------------------------------------

SAMPLE_META = """Ism: Dilnoza Karimova
Telefon raqami: 00 111 22 33
Yoshi: 24
tumani: Yunusobod
kurs: Buxgalteriya"""

SAMPLE_SITE = """YANGI ARIZA
Ismi: Жасур
Yoshi: 31
Raqami: +998(00)111-22-44
Tuman: Qibray
Tanlagan kursi: komp savodxonlik
Qo'shimcha aloqa: JASUR | p:+998001112255"""

SAMPLE_UNTIDY = """Ism: malika
Telefon raqami: 998001112266, 00.111.22.77
Yoshi: 16
tumani: chilonzor t
kurs: massaj, vizaj"""

SAMPLE_SHORT = "Malika, 00 111 22 33, massaj, Chilonzor"

# --- builder --------------------------------------------------------------------------------------------

FIELDS = ("name", "phone", "age", "district", "course")
PERSON = {
    "name": "Dilnoza Karimova",
    "phone": "+998 00 111-22-33",
    "age": "24",
    "district": "Yunusobod",
    "course": "Buxgalteriya",
}
CYRILLIC_PERSON = {
    "name": "Дилноза Каримова",
    "phone": "+998 00 111-22-33",
    "age": "24",
    "district": "Юнусобод",
    "course": "Бухгалтерия",
}

Labels = Mapping[str, str]
LABELS: dict[str, Labels] = {
    "meta": dict(zip(FIELDS, ("Ism", "Telefon raqami", "Yoshi", "tumani", "kurs"), strict=True)),
    "site": dict(zip(FIELDS, ("Ismi", "Raqami", "Yoshi", "Tuman", "Tanlagan kursi"), strict=True)),
    "form": dict(zip(FIELDS, ("F.I.Sh.", "Tel", "Yosh", "Hudud", "Yo'nalish"), strict=True)),
    "caps": dict(zip(FIELDS, ("ISM FAMILIYA", "NOMER", "YOSHINGIZ", "MANZIL", "KASB"), strict=True)),
    "cyrillic": dict(zip(FIELDS, ("Исми", "Телефон рақами", "Ёши", "Тумани", "Курси"), strict=True)),
    "russian": dict(zip(FIELDS, ("Имя", "Номер телефона", "Возраст", "Район", "Направление"), strict=True)),
}
QUESTIONS: Labels = {
    "name": "Ismingiz nima?",
    "phone": "Siz bilan bog'lanish uchun telefon raqamingiz?",
    "age": "Yoshingiz nechada?",
    "district": "Qaysi tumanda yashaysiz?",
    "course": "Qaysi kursga yozilmoqchisiz?",
}

Style = Callable[[Sequence[tuple[str, str]]], str]
STYLES: dict[str, Style] = {
    "colon": lambda rows: "\n".join(f"{label}: {value}" for label, value in rows),
    "dash": lambda rows: "\n".join(f"{label} - {value}" for label, value in rows),
    "long-dash": lambda rows: "\n".join(f"{label} — {value}" for label, value in rows),
    "equals": lambda rows: "\n".join(f"{label}={value}" for label, value in rows),
    "glued": lambda rows: "\n".join(f"{label}:{value}" for label, value in rows),
    "space": lambda rows: "\n".join(f"{label} {value}" for label, value in rows),
    "next-line": lambda rows: "\n".join(f"{label}:\n{value}" for label, value in rows),
    "bare-next-line": lambda rows: "\n".join(f"{label}\n{value}" for label, value in rows),
    "one-line": lambda rows: ", ".join(f"{label}: {value}" for label, value in rows),
    "no-commas": lambda rows: " ".join(f"{label}: {value}" for label, value in rows),
    "blank-lines": lambda rows: (
        "\n\n  \n" + "\n\n\n".join(f"  {label} :   {value}  " for label, value in rows)
    ),
    "bold": lambda rows: "\n".join(f"**{label}:** __{value}__" for label, value in rows),
    "numbered": lambda rows: "\n".join(f"{i}. {label}: {value}" for i, (label, value) in enumerate(rows, 1)),
    "bullets": lambda rows: "\n".join(f"• {label}: {value};" for label, value in rows),
    "emoji": lambda rows: (
        "🔥🔥🔥\n" + "\n".join(f"✅ {label}: {value} 🌸" for label, value in rows) + "\n👇👇👇"
    ),
    "keycaps": lambda rows: "\n".join(f"{i}️⃣ {label}: {value}" for i, (label, value) in enumerate(rows, 1)),
}


@dataclass(frozen=True, slots=True)
class CardCase:
    """A card and what must be read from it (None: the field is absent)."""

    id: str
    text: str
    name: str | None = PERSON["name"]
    phones: tuple[str, ...] = ("+998001112233",)  # E.164, or the raw text of an invalid number
    age: int | None = 24
    district: str | None = PERSON["district"]
    course: str | None = PERSON["course"]


def write(labels: Labels, style: str, person: Labels = PERSON, fields: Sequence[str] = FIELDS) -> str:
    return STYLES[style]([(labels[field], person[field]) for field in fields])


def built_cases() -> Iterator[CardCase]:
    """Every style with some label set, every label set with a colon, then holes and shuffled fields."""

    def case(case_id: str, text: str, **expected: Any) -> CardCase:
        return CardCase(case_id, text, **expected)

    names = tuple(LABELS)
    for number, style in enumerate(STYLES):
        yield case(f"{style}/meta", write(LABELS["meta"], style))
        other = names[1 + number % (len(names) - 1)]
        yield case(f"{style}/{other}", write(LABELS[other], style))
    cyrillic = {field: CYRILLIC_PERSON[field] for field in ("name", "district", "course")}
    for labels in ("cyrillic", "russian"):
        yield case(f"cyrillic-values/{labels}", write(LABELS[labels], "colon", CYRILLIC_PERSON), **cyrillic)
    yield case("questions/next-line", write(QUESTIONS, "bare-next-line"))
    yield case("questions/one-line", write(QUESTIONS, "space"))
    statements = {field: label.rstrip("?") for field, label in QUESTIONS.items()}
    yield case("questions/colon", write(statements, "colon"))

    for hole in FIELDS:
        rest = [field for field in FIELDS if field != hole]
        absent: dict[str, Any] = {"phones": ()} if hole == "phone" else {hole: None}
        yield case(f"without/{hole}", write(LABELS["meta"], "colon", fields=rest), **absent)
        yield case(f"empty/{hole}", write(LABELS["site"], "colon", {**PERSON, hole: "-"}), **absent)

    rng = random.Random(2026)
    for number in range(6):
        order = rng.sample(FIELDS, len(FIELDS))
        labels, style = rng.choice(names), rng.choice(("colon", "dash", "one-line", "next-line"))
        yield case(f"shuffled/{number}-{labels}-{style}", write(LABELS[labels], style, fields=order))
