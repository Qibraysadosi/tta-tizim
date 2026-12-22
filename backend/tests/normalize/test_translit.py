"""Any Uzbek alphabet -> the common Latin spelling (TZ 4.4, step 1)."""

from __future__ import annotations

import random
import string
import unicodedata

import pytest

from app.services.normalize import fold_word, normalize_text, to_latin
from app.services.normalize.translit import APOSTROPHES

# The complete Uzbek Cyrillic alphabet, letter by letter; "е" stands after a consonant here.
UZBEK_ALPHABET = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "ё": "yo", "ж": "j", "з": "z", "и": "i", "й": "y",
    "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "x", "ц": "ts", "ч": "ch", "ш": "sh", "ъ": "'", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "ў": "o'", "қ": "q", "ғ": "g'", "ҳ": "h",
    # Russian letters that the Uzbek alphabet does not have.
    "щ": "sh", "ы": "i",
}  # fmt: skip

WORDS = [
    # TZ 4.4 and appendix B
    ("Каримова Дилноза Алишер қизи", "Karimova Dilnoza Alisher qizi"),
    ("Турсунов Бекзод Анварович", "Tursunov Bekzod Anvarovich"),
    ("Ҳасанова Малика", "Hasanova Malika"),
    ("Жасур", "Jasur"),
    ("Мўминова Нодира", "Mo'minova Nodira"),
    ("Ғуломов Отабек", "G'ulomov Otabek"),
    ("Чиланзар", "Chilanzar"),
    # "е" is "ye" at the beginning of a word, after a vowel and after the two signs
    ("Абдуллаев", "Abdullayev"),
    ("Елена", "Yelena"),
    ("Сергеевна", "Sergeyevna"),
    ("Бекзод", "Bekzod"),
    ("Васильев", "Vasilyev"),
    ("объект", "ob'yekt"),
    ("Анна-Ева", "Anna-Yeva"),
    ("(Елена)", "(Yelena)"),
    ("Эшмат", "Eshmat"),
    ("Поэт Аэлита", "Poet Aelita"),
    # signs, double letters, letters that need two Latin ones
    ("Раъно Шаъбонова", "Ra'no Sha'bonova"),
    ("Наталья", "Natalya"),
    ("Исҳоқов", "Is'hoqov"),
    ("ИСҲОҚ", "IS'HOQ"),
    ("Цой Щербакова", "Tsoy Sherbakova"),
    ("Рыжов", "Rijov"),
    ("Юлдуз Яхёева", "Yulduz Yaxyoyeva"),
    # capitals
    ("ШАҲНОЗА", "SHAHNOZA"),
    ("Шаҳноза", "Shahnoza"),
    ("ЎҒЛИ", "O'G'LI"),
    ("ЁШ", "YOSH"),
    ("Ш.", "Sh."),
    ("Ч Ш", "Ch Sh"),
    ("ЯНГИ КУРС", "YANGI KURS"),
    # Karakalpak, Kazakh and Tajik letters
    ("Әжинияз", "Ajiniyaz"),
    ("Өтегенов", "O'tegenov"),
    ("Гүлжан", "Guljan"),
    ("Айнұр", "Aynur"),
    ("Таңирберген", "Tangirbergen"),
    ("Әлішер", "Alisher"),
    ("Саидӣ", "Saidi"),
    ("Рӯзӣ", "Ro'zi"),
    ("Ҷамшед", "Jamshed"),
    # the renewed Latin alphabet, the Karakalpak one and Turkish keyboards
    ("Şahnoza", "Shahnoza"),
    ("ŞAHNOZA", "SHAHNOZA"),
    ("Çaroş", "Charosh"),
    ("Öktam oğli", "O'ktam og'li"),
    ("Mo‘minova Go‘zal", "Mo'minova Go'zal"),
    ("Ǵayrat Ámet", "G'ayrat Amet"),
    ("İroda", "Iroda"),
    ("Qızı", "Qizi"),
    ("Əliyev", "Aliyev"),
    # letters found by a long press on a phone keyboard
    ("Gòzal", "Go'zal"),
    ("Õktam", "O'ktam"),
    ("Yóldosh", "Yo'ldosh"),
    ("Málika", "Malika"),
    # both keyboards in one word
    ("Dilnоzа", "Dilnoza"),
    ("Кarimova", "Karimova"),
    ("Kаримова", "Karimova"),
    ("Шahnoza", "Shahnoza"),
    ("Сhilonzor", "Chilonzor"),
    ("СHILONZOR", "CHILONZOR"),
    ("Cардор", "Sardor"),
    ("Cергей", "Sergey"),
    ("СMM", "SMM"),
    # letters that arrive as two characters, stress marks, styled letters, invisible marks
    ("Гаи\u0306рат", "Gayrat"),
    ("У\u0306ткир", "O'tkir"),
    ("G\u0306ayrat", "G'ayrat"),
    ("Кари\u0301мова", "Karimova"),
    ("\U0001d4d3\U0001d4f2\U0001d4f5\U0001d4f7\U0001d4f8\U0001d503\U0001d4ea", "Dilnoza"),
    ("Ｄｉｌｎｏｚａ", "Dilnoza"),
    ("\u200eDil\u200bnoza\ufeff", "Dilnoza"),
    # everything else stays
    ("Дилноза™ 💐", "Dilnoza™ 💐"),
    ("张伟 محمد", "张伟 محمد"),
    ("1С + 24/7", "1S + 24/7"),
]


@pytest.mark.parametrize(("cyrillic", "latin"), UZBEK_ALPHABET.items())
def test_every_letter_of_the_alphabet(cyrillic: str, latin: str) -> None:
    assert to_latin(f"б{cyrillic}б") == f"b{latin}b"
    assert to_latin(f"Б{cyrillic.upper()}Б") == f"B{latin.upper()}B"


@pytest.mark.parametrize(("text", "expected"), WORDS)
def test_words(text: str, expected: str) -> None:
    assert to_latin(text) == expected


@pytest.mark.parametrize("mark", APOSTROPHES)
def test_every_apostrophe_becomes_the_plain_one(mark: str) -> None:
    assert to_latin(f"O{mark}ktam G{mark}ayrat") == "O'ktam G'ayrat"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Kurs nomi:", "kurs nomi"),
        ("  Телефон   рақами  ", "telefon raqami"),
        ("Qo'shimcha_aloqa", "qoshimcha aloqa"),
        ("Mirzo Ulugʻbek t.", "mirzo ulugbek t"),
        ("Ф.И.Ш.", "f i sh"),
        ("«Билим ва ҳунар» ўқув маркази", "bilim va hunar oquv markazi"),
        ("№ 1С-24", "1s 24"),
        ("Bòstonliq", "bostonliq"),
        ("💐 — !", ""),
        ("", ""),
    ],
)
def test_text_of_headings_and_dictionary_keys(raw: str, expected: str) -> None:
    assert normalize_text(raw) == expected


def test_plain_latin_stays_as_it_is() -> None:
    rng = random.Random(2608)
    alphabet = string.printable.replace("`", "")
    for _ in range(2_000):
        text = "".join(rng.choices(alphabet, k=rng.randrange(30)))
        assert to_latin(text) == text


def test_random_unicode_never_fails_and_a_second_pass_changes_nothing() -> None:
    rng = random.Random(1991)
    for _ in range(3_000):
        # Half of the characters come from the alphabets people really use.
        chars = [chr(rng.choice((rng.randrange(0x600), rng.randrange(0x110000)))) for _ in range(12)]
        text = "".join(char for char in chars if unicodedata.category(char) != "Cs")
        latin = to_latin(text)
        assert to_latin(latin) == latin, ascii(text)
        key = normalize_text(text)
        assert normalize_text(key) == key, ascii(text)
        assert key.replace(" ", "").isalnum() or not key, ascii(text)
        assert key.isascii(), ascii(text)
        folded = fold_word(text)
        assert fold_word(folded) == folded, ascii(text)
