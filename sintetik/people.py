"""Invented people: random combinations of common Uzbek names, phones from the non-existent +998 00 range."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field

FEMALE = """
Dilnoza Malika Nodira Zarina Gulnora Shahnoza Madina Sevara Nilufar Kamola Feruza Aziza Umida Lola
Barno Mohira Charos Durdona Fotima Zuhra Gavhar Hilola Iroda Jamila Laylo Maftuna Nargiza Oydin
Parizoda Ra'no Sabina Tamara Umrinisa Vazira Xurshida Yulduz Ziyoda Shoira Dildora Munisa Robiya
Saodat Nozima Mushtariy Go'zal O'g'iloy
""".split()  # noqa: SIM905

MALE = """
Jasur Bekzod Sardor Otabek Alisher Anvar Botir Davron Eldor Farrux G'ayrat Husan Ilhom Javohir
Kamron Laziz Mirzo Nodir Odil Rustam Sherzod Temur Ulug'bek Vali Xurshid Yorqin Zafar Shoxrux
Doniyor Asadbek Azizbek Islom Murod Oybek Ravshan Sanjar Shavkat Ulmas Bobur Diyor Hasan Jamshid
Komil Lutfulla Mansur Nurbek O'tkir Sirojiddin
""".split()  # noqa: SIM905

# Masculine surnames; the feminine form gets an extra "a".
SURNAMES = """
Karimov Rahimov Aliyev Tursunov Yusupov Abdullayev G'ulomov Mo'minov Hasanov Xoliqov Ergashev
Ismoilov Jo'rayev Qodirov Sobirov Toshmatov Umarov Valiyev Xudoyberdiyev Yo'ldoshev Zokirov Shodiyev
Choriyev Boboyev Davlatov Eshonqulov Fayziyev Hamidov Ibragimov Jalilov Komilov Latipov Mirzayev
Nazarov Ochilov Po'latov Rajabov Saidov To'xtayev Usmonov Vohidov Xolmatov Yaqubov Ziyodullayev
Sharipov Berdiyev Do'stov Egamberdiyev Haydarov Ikromov Joniyev Mamatov Normatov Olimov Qosimov
Rustamov Sattorov Temirov Turg'unov Nurmatov Azimov Baxtiyorov Hakimov
""".split()  # noqa: SIM905

CYRILLIC = {
    "sh": "ш", "ch": "ч", "yo": "ё", "yu": "ю", "ya": "я", "ye": "е", "o'": "ў", "g'": "ғ",
    "a": "а", "b": "б", "d": "д", "e": "е", "f": "ф", "g": "г", "h": "ҳ", "i": "и", "j": "ж", "k": "к",
    "l": "л", "m": "м", "n": "н", "o": "о", "p": "п", "q": "қ", "r": "р", "s": "с", "t": "т", "u": "у",
    "v": "в", "x": "х", "y": "й", "z": "з", "'": "ъ",
}  # fmt: skip


def to_cyrillic(text: str) -> str:
    """Latin -> Uzbek Cyrillic, good enough for generated names and headings."""
    out: list[str] = []
    i = 0
    while i < len(text):
        for size in (2, 1):
            chunk = text[i : i + size]
            letter = CYRILLIC.get(chunk.lower())
            if letter and len(chunk) == size:
                if letter == "е" and size == 1 and (i == 0 or not text[i - 1].isalpha()):
                    letter = "э"
                out.append(letter.upper() if chunk[0].isupper() else letter)
                i += size
                break
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


SON = "o'g'li"


@dataclass(slots=True)
class Person:
    id: int
    is_female: bool
    first: str
    last: str
    father: str
    phone: str  # nine national digits, always starting with 00
    extra_phone: str | None
    age: int
    district: int
    courses: list[int] = field(default_factory=list)

    @property
    def patronymic(self) -> str:
        return f"{self.father} {'qizi' if self.is_female else SON}"

    @property
    def official_name(self) -> str:
        """The order used by state systems: surname, first name, patronymic."""
        return f"{self.last} {self.first} {self.patronymic}"


class PeopleFactory:
    def __init__(self, rng: random.Random, districts: list[float]) -> None:
        self._rng = rng
        self._district_weights = districts
        self._used_phones: set[str] = set()
        self._next_id = 1

    def _phone(self) -> str:
        while True:
            number = f"00{self._rng.randrange(10_000_000):07d}"
            if number not in self._used_phones:
                self._used_phones.add(number)
                return number

    def person(self) -> Person:
        rng = self._rng
        is_female = rng.random() < 0.68
        surname = rng.choice(SURNAMES)
        person = Person(
            id=self._next_id,
            is_female=is_female,
            first=rng.choice(FEMALE if is_female else MALE),
            last=surname + "a" if is_female else surname,
            father=rng.choice(MALE),
            phone=self._phone(),
            extra_phone=self._phone() if rng.random() < 0.2 else None,
            age=min(max(int(rng.gauss(29, 9)), 15), 62),
            district=rng.choices(range(len(self._district_weights)), self._district_weights)[0],
        )
        self._next_id += 1
        return person


def messy_phone(rng: random.Random, digits: str) -> str:
    """One of the many ways people type a phone number."""
    a, b, c, d = digits[:2], digits[2:5], digits[5:7], digits[7:]
    return rng.choice(
        [
            f"+998{digits}",
            f"998{digits}",
            digits,
            f"{a} {b} {c} {d}",
            f"+998 {a} {b} {c} {d}",
            f"+998 ({a}) {b}-{c}-{d}",
            f"{a}.{b}.{c}.{d}",
            f"{a}-{b}-{c}-{d}",
            f"998 {a} {b}{c}{d}",
        ]
    )


def broken_phone(rng: random.Random, digits: str) -> str:
    """A number with a missing or an extra digit."""
    return digits[:-2] if rng.random() < 0.6 else f"998{digits}{rng.randrange(10)}{rng.randrange(10)}"


def messy_name(rng: random.Random, person: Person) -> str:
    """How a person writes his or her own name in an advert form."""
    kind = rng.random()
    if kind < 0.30:
        name = person.first
    elif kind < 0.62:
        name = f"{person.first} {person.last}"
    elif kind < 0.86:
        name = f"{person.last} {person.first}"
    else:
        name = person.official_name
    if rng.random() < 0.03 and len(person.last) > 7 and person.last in name:
        name = name.replace(person.last, _typo(rng, person.last))
    style = rng.random()
    if style < 0.18:
        name = to_cyrillic(name)
    elif style < 0.24:
        name = re.sub(r"(?<![SsCc])h", "x", re.sub(r"\bH", "X", name))
    if rng.random() < 0.10:
        name = name.lower()
    elif rng.random() < 0.05:
        name = name.upper()
    return name


def _typo(rng: random.Random, word: str) -> str:
    """Replace one inner vowel, the most common slip."""
    vowels = [i for i in range(1, len(word) - 1) if word[i] in "aiou" and word[i + 1] != "'"]
    if not vowels:
        return word
    i = rng.choice(vowels)
    return word[:i] + rng.choice([v for v in "aio" if v != word[i]]) + word[i + 1 :]
