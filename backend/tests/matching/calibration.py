"""How alike must two full names be? Synthetic name pairs for choosing the two thresholds of Q1 (TZ 4.6).

The set is harder than life on purpose: about half of the pairs are different people with confusable names.
The results are in docs/KORSATKICHLAR.md. After a change in name cleaning print the tables again:

    cd backend && PYTHONPATH=.. .venv/bin/python -m tests.matching.calibration
"""

from __future__ import annotations

import random
import re
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from functools import cached_property

from sintetik.people import MALE, PeopleFactory, Person, to_cyrillic

from app.services.app_settings import MatchingSettings
from app.services.normalize import name_similarity, parse_name

PAIRS_PER_KIND = 250
# (exact_threshold, check_threshold)
GRID = (
    (0.95, 0.95),
    (0.95, 0.93),
    (0.95, 0.90),
    (0.95, 0.88),
    (0.95, 0.80),
    (0.95, 0.60),
    (0.93, 0.88),
    (0.90, 0.88),
    (0.88, 0.88),
)

# Different names that look alike.
WOMEN = """
Dilnoza/Dilfuza Dilnoza/Dildora Dilfuza/Dilafruz Dilbar/Dildora Gulnora/Gulnoza Gulchehra/Gulsara
Malika/Madina Kamola/Komila Shahnoza/Shahzoda Nilufar/Nigora Nargiza/Nafisa Sabina/Sabrina Zarina/Karina
Zarina/Zamira
Mohira/Mohina Munira/Munisa Saida/Sayyora Zuhra/Zahro Nodira/Nozima Umida/Umrinisa Sevara/Sevinch Lola/Laylo
Iroda/Ibodat Aziza/Azima Halima/Salima Jamila/Kamila Oydin/Oygul Feruza/Fotima Hilola/Halima Barno/Bahora
""".split()  # noqa: SIM905
MEN = """
Jasur/Mansur Sardor/Sarvar Botir/Bobur Anvar/Akbar Sherzod/Shahzod Jamshid/Jahongir Ravshan/Rashid
Alisher/Sherali Otabek/Oybek Olim/Halim Karim/Rahim Nodir/Qodir Aziz/Azim Islom/Ilhom Hasan/Husan
Rustam/Ruslan Shavkat/Shuhrat Farrux/Farhod Davron/Davlat Baxtiyor/Bahodir Murod/Mirzo Doniyor/Dilshod
Sanjar/Sarvar Temur/Tohir Zafar/Zohid Umar/Usmon Sobir/Sodiq Vali/Ali Eldor/Elyor Komil/Kamol
""".split()  # noqa: SIM905
BROTHER_AND_SISTER = """
Nodir/Nodira Umid/Umida Aziz/Aziza Xurshid/Xurshida Komil/Komila Jamil/Jamila Salim/Salima Karim/Karima
Farid/Farida Rashid/Rashida Said/Saida Feruz/Feruza Latif/Latifa Nazir/Nazira Munir/Munira Zokir/Zokira
""".split()  # noqa: SIM905
SURNAMES = """
Aliyev/Valiyev Karimov/Rahimov Rahimov/Rahmonov Hasanov/Husanov Yusupov/Yunusov Umarov/Usmonov Saidov/Sodiqov
Nazarov/Nizomov Toshmatov/Eshmatov Ergashev/Eshonov Mirzayev/Murodov Qodirov/Nodirov Haydarov/Haqqulov
Abdullayev/Abdurahmonov Ismoilov/Ismatov Jo'rayev/Jabborov Olimov/Halimov Salimov/Halimov Azimov/Nazimov
Nurmatov/Normatov Tursunov/Turg'unov Boboyev/Botirov Ibrohimov/Ikromov G'aniyev/G'afurov Xolmatov/Xolmurodov
Po'latov/Pirmatov Shodiyev/Shokirov Rustamov/Ro'ziyev Nosirov/Nazarov Sobirov/Sodirov Zokirov/Shokirov
Komilov/Kamolov Jalilov/Jalolov Fayziyev/Fozilov Bozorov/Boqiyev Hamidov/Hamroyev
""".split()  # noqa: SIM905
UNISEX = ("Barno", "Davlat", "Farog'at", "Istiqlol", "Muhabbat", "Saodat", "Shahlo", "Ziyo")
# Neighbouring keys of a phone keyboard.
NEAR_KEYS = {
    "a": "sq", "b": "vn", "c": "xv", "d": "sf", "e": "rw", "f": "dg", "g": "fh", "h": "gj", "i": "uo",
    "j": "hk", "k": "jl", "l": "k", "m": "n", "n": "bm", "o": "ip", "p": "o", "q": "aw", "r": "et", "s": "ad",
    "t": "ry", "u": "yi", "v": "cb", "x": "zc", "y": "tu", "z": "xs",
}  # fmt: skip


@dataclass(frozen=True)
class Pair:
    kind: str
    is_same: bool
    written: str  # by a person in an advert form
    official: str  # in the voucher system

    @cached_property
    def similarity(self) -> float:
        return round(name_similarity(parse_name(self.written), parse_name(self.official)), 4)


@dataclass(frozen=True)
class Quality:
    """Shares between 0 and 1; "unmarked" is what the panel shows without "tekshirib ko'ring"."""

    precision: float
    recall: float
    unmarked_precision: float
    marked: float  # share of found pairs that somebody has to look at

    @property
    def f1(self) -> float:
        return 2 * self.precision * self.recall / (self.precision + self.recall)


def evaluate(pairs: Sequence[Pair], exact: float, check: float) -> Quality:
    found = [pair for pair in pairs if pair.similarity >= check]
    unmarked = [pair for pair in found if pair.similarity >= exact]
    true = sum(pair.is_same for pair in found)
    return Quality(
        precision=true / len(found),
        recall=true / sum(pair.is_same for pair in pairs),
        unmarked_precision=sum(pair.is_same for pair in unmarked) / len(unmarked),
        marked=1 - len(unmarked) / len(found),
    )


# --- the same person, written differently ---


def _any_order(rng: random.Random, first: str, last: str) -> str:
    return f"{first} {last}" if rng.random() < 0.5 else f"{last} {first}"


def _own_spelling(rng: random.Random, person: Person) -> str:
    """Another alphabet, x for h, forgotten apostrophes, any order, sometimes with the patronymic."""
    name = _any_order(rng, person.first, person.last)
    if rng.random() < 0.3:
        name += f" {person.patronymic}"
    if rng.random() < 0.4:
        return to_cyrillic(name)
    if rng.random() < 0.3:
        name = name.replace("H", "X").replace("ah", "ax")
    return name.replace("'", "") if rng.random() < 0.5 else name


def _slip(rng: random.Random, word: str) -> str:
    """One typing mistake: a neighbouring key, a missing or an extra letter, two swapped letters."""
    i = rng.choice([i for i in range(1, len(word) - 1) if word[i : i + 2].isalpha()])
    near = rng.choice(NEAR_KEYS[word[i]])
    return rng.choice(
        [
            word[:i] + near + word[i + 1 :],
            word[:i] + word[i + 1 :],
            word[:i] + near + word[i:],
            word[:i] + word[i + 1] + word[i] + word[i + 2 :],
        ]
    )


def _slip_in_surname(rng: random.Random, person: Person) -> str:
    return _any_order(rng, person.first, _slip(rng, person.last))


def _slip_in_first_name(rng: random.Random, person: Person) -> str:
    return _any_order(rng, _slip(rng, person.first), person.last)


def _russian_spelling(rng: random.Random, person: Person) -> str:
    """The way names stand in Russian documents: a for o, k for q. The surname ending stays."""
    words = (re.sub("o(?!va?$)", "a", word.replace("o'", "u")) for word in (person.first, person.last))
    first, last = (word.replace("O", "A").replace("Q", "K").replace("q", "k") for word in words)
    return _any_order(rng, first, last)


def _other_gender_ending(rng: random.Random, person: Person) -> str:
    last = person.last.removesuffix("a") if person.is_female else person.last + "a"
    return _any_order(rng, person.first, last)


def _pet_name(rng: random.Random, person: Person) -> str:
    ending = rng.choice(("xon", "oy") if person.is_female else ("jon", "bek"))
    return _any_order(rng, person.first + ending, person.last)


SAME: dict[str, Callable[[random.Random, Person], str]] = {
    "boshqa alifbo, so'zlar tartibi, x va h kabi farqlar": _own_spelling,
    "familiyada bitta harf xato (Karimiva)": _slip_in_surname,
    "ismda bitta harf xato (Dilniza)": _slip_in_first_name,
    "ruscha yozilish (Olimov — Alimov)": _russian_spelling,
    "familiyada «-a» tushib qolgan yoki ortiqcha": _other_gender_ending,
    "ismga qo'shimcha qo'shilgan (Dilnozaxon)": _pet_name,
}


# --- different people with confusable names: how one writes, how the other one is registered ---
# The name pairs take turns, so that every one of them has the same weight in the result.


def _alike_first_names(rng: random.Random, person: Person, turn: int) -> tuple[str, str]:
    """Brothers or sisters: everything but the first name is equal."""
    one, two = _names(rng, WOMEN if person.is_female else MEN, turn)
    return _own_spelling(rng, replace(person, first=one)), replace(person, first=two).official_name


def _alike_surnames(rng: random.Random, person: Person, turn: int) -> tuple[str, str]:
    ending = "a" if person.is_female else ""
    one, two = _names(rng, SURNAMES, turn)
    other = replace(person, last=two + ending, father=_another(rng, person.father))
    return _own_spelling(rng, replace(person, last=one + ending)), other.official_name


def _exchanged_words(rng: random.Random, person: Person, turn: int) -> tuple[str, str]:
    one, two = _names(rng, MEN, turn)
    last = {name: name + ("yev" if name[-1] in "aeiou" else "ov") for name in (one, two)}
    man = replace(person, is_female=False)
    return _any_order(rng, two, last[one]), replace(man, first=one, last=last[two]).official_name


def _brother_and_sister(rng: random.Random, person: Person, turn: int) -> tuple[str, str]:
    his, her = BROTHER_AND_SISTER[turn % len(BROTHER_AND_SISTER)].split("/")
    last = person.last.removesuffix("a")
    sister = replace(person, first=her, last=last + "a", is_female=True)
    return _own_spelling(rng, replace(person, first=his, last=last, is_female=False)), sister.official_name


def _man_and_woman(rng: random.Random, person: Person, turn: int) -> tuple[str, str]:
    first, last = UNISEX[turn % len(UNISEX)], person.last.removesuffix("a")
    man = replace(person, first=first, last=last, is_female=False)
    woman = replace(man, last=last + "a", father=_another(rng, man.father), is_female=True)
    return _own_spelling(rng, man), woman.official_name


def _namesakes(rng: random.Random, person: Person, _turn: int) -> tuple[str, str]:
    return person.official_name, replace(person, father=_another(rng, person.father)).official_name


def _names(rng: random.Random, pairs: Sequence[str], turn: int) -> list[str]:
    return rng.sample(pairs[turn % len(pairs)].split("/"), 2)


def _another(rng: random.Random, father: str) -> str:
    return rng.choice([name for name in MALE if name != father])


DIFFERENT: dict[str, Callable[[random.Random, Person, int], tuple[str, str]]] = {
    "o'xshash ism (Dilnoza — Dilfuza)": _alike_first_names,
    "o'xshash familiya (Karimov — Rahimov)": _alike_surnames,
    "ism va familiya almashgan (Aliyev Vali — Valiyev Ali)": _exchanged_words,
    "aka va singil (Karimov Nodir — Karimova Nodira)": _brother_and_sister,
    "bir xil ismli erkak va ayol (Karimov Davlat — Karimova Davlat)": _man_and_woman,
    "adash, otasining ismi boshqa": _namesakes,
}


def build_pairs(seed: int = 2026) -> list[Pair]:
    """The same seed gives the same pairs."""
    rng = random.Random(seed)
    people = PeopleFactory(rng, [1.0])
    pairs = []
    for turn in range(PAIRS_PER_KIND):
        for kind, write in SAME.items():
            person = people.person()
            pairs.append(Pair(kind, True, write(rng, person), to_cyrillic(person.official_name)))
        for kind, confuse in DIFFERENT.items():
            written, official = confuse(rng, people.person(), turn)
            pairs.append(Pair(kind, False, written, to_cyrillic(official)))
    return pairs


# --- tables for the document ---


def _percent(share: float) -> str:
    return f"{100 * share:.1f}%".replace(".", ",")


def report(pairs: Sequence[Pair]) -> Iterable[str]:
    """Two Markdown tables: how the thresholds compare, and what the defaults do with every kind of pair."""
    yield "| Yuqori | Quyi | Aniqlik | To'liqlik | F1 | Belgisiz natija aniqligi | Tekshiriladigani |"
    yield "|---|---|---|---|---|---|---|"
    for exact, check in GRID:
        q = evaluate(pairs, exact, check)
        shares = (q.precision, q.recall, q.f1, q.unmarked_precision, q.marked)
        limits = f"| {exact:.2f} | {check:.2f} |".replace(".", ",")
        yield f"{limits} {' | '.join(map(_percent, shares))} |"
    yield ""
    yield "| Juftlik | Bitta odammi | Bor | Bor, tekshirib ko'ring | Yo'q |"
    yield "|---|---|---|---|---|"
    defaults = MatchingSettings()
    for kind in (*SAME, *DIFFERENT):
        scores = [pair.similarity for pair in pairs if pair.kind == kind]
        found = sum(score >= defaults.check_threshold for score in scores)
        unmarked = sum(score >= defaults.exact_threshold for score in scores)
        same = "ha" if kind in SAME else "yo'q"
        yield f"| {kind} | {same} | {unmarked} | {found - unmarked} | {len(scores) - found} |"


if __name__ == "__main__":
    sys.stdout.write("\n".join(report(build_pairs())) + "\n")
