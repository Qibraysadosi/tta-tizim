"""Personal names: parts, comparison key, likeness (TZ 4.4, appendix B). All names are invented."""

from __future__ import annotations

import random
import unicodedata

import pytest
from sintetik.people import FEMALE, MALE, SURNAMES, PeopleFactory, to_cyrillic

from app.models.enums import NameLevel
from app.services.normalize import ParsedName, fold_word, name_similarity, parse_name, same_person_key

FIRST_ONLY, FIRST_LAST, FULL = NameLevel.FIRST_ONLY, NameLevel.FIRST_LAST, NameLevel.FULL

TZ_TABLE_B = [
    ("Каримова Дилноза Алишер қизи", "Dilnoza Karimova", True),
    ("Xasanov Jasur", "Hasanov Jasur", True),
    ("G'ulomov Otabek", "Gulomov Otabek", True),
    ("Abdullayev Sardor", "Abdullaev Sardor", True),
    ("Mo'minova Nodira", "Muminova Nodira", True),
    ("Rahimova Zarina", "Raximova Zarina", True),
    ("Tursunov Bekzod Anvar o'g'li", "Турсунов Бекзод Анварович", True),
    ("Aliyev Vali", "Vali Aliyev", True),
    ("Karimova Dilnoza", "Karimova Dilfuza", False),
    ("Aliyev Vali", "Valiyev Ali", False),
]

# Appendix C has further pairs of the same person: S1, S10, S11 and S12.
SAME_PERSON = [
    ("Karimova Dilnoza", "Каримова Дилноза Алишер қизи"),
    ("Tursunov Bekzod Anvar o'g'li", "Турсунов Бекзод Анварович"),
    ("Vali Aliyev", "Алиев Вали"),
    ("Xasanov Jasur", "Ҳасанов Жасур"),
    # alphabets and capitals
    ("KARIMOVA DILNOZA", "karimova dilnoza"),
    ("КАРИМОВА ДИЛНОЗА", "Karimova Dilnoza"),
    ("Şodiyeva Gülnora", "Shodiyeva Gulnora"),
    ("Öktamov Çaros", "O'ktamov Charos"),
    ("Ğulomov Otabek", "Ғуломов Отабек"),
    ("Yòldosheva Gòzal", "Йўлдошева Гўзал"),
    ("Кarimova Dilnоzа", "Karimova Dilnoza"),
    # letters that are mixed up all the time
    ("Yo‘ldosheva Go‘zal", "Yuldosheva Guzal"),
    ("Yo'ldosheva Go'zal", "Yoldosheva Gozal"),
    ("Normatov Sanjar", "Nurmatov Sanjar"),
    ("Xo'jayev Saidakbarxon", "Ho`jaev Saidakbarhon"),
    ("G'aniyeva O'g'iloy", "Ganieva Ugiloy"),
    ("Qodirova Mohira", "Qodirova Moxira"),
    ("Djalilov Djamshid", "Jalilov Jamshid"),
    ("Джалилов Жамшид", "Jalilov Jamshid"),
    ("Zhalilov Zhasur", "Jalilov Jasur"),
    ("Khasanov Shokhrukh", "Hasanov Shohruh"),
    ("Hasanov Shoxrux", "Ҳасанов Шоҳруҳ"),
    ("Rahmatullaev Lutfullo", "Raxmatulayev Lutfulo"),
    ("Yunusov Murod", "Юнусов Мурод"),
    ("Is'hoqov Ma'ruf", "Ishoqov Maruf"),
    ("Isxoqov Maʼruf", "Исҳоқов Маъруф"),
    ("Sayfullayeva Oydin", "Saifullaeva Oidin"),
    ("Tillayeva Ra'no", "Tilaeva Rano"),
    ("Yusupova Yulduz", "Юсупова Юлдуз"),
    ("Ergashev Elyor", "Эргашев Элёр"),
    ("Yergashev Elyor", "Ergashev Elyor"),
    ("Yakubova Zebo", "Якубова Зебо"),
    # word order, patronymics, filler words
    ("Dilnoza Alisher qizi Karimova", "Karimova Dilnoza"),
    ("Alisher qizi Karimova Dilnoza", "Karimova Dilnoza"),
    ("Karimova Dilnoza Alisherqizi", "Karimova Dilnoza Alisher qizi"),
    ("Karimova Dilnoza Alisher-qizi", "Dilnoza Karimova"),
    ("Иванова Мария Сергеевна", "Мария Иванова"),
    ("Мария Сергеевна Иванова", "Ivanova Mariya"),
    ("Dilnoza opa Karimova", "Karimova Dilnoza"),
    ("Karimova Dilnoza (test)", "Karimova Dilnoza"),
    ("Ism: Dilnoza Karimova", "Karimova Dilnoza"),
    # double names
    ("Karimov Muhammad Ali", "Karimov Muhammadali"),
    ("Karimov Muhammad-Ali", "Karimov Muxammadali"),
    ("Rahimov Abdul Aziz Olim o'g'li", "Rahimov Abdulaziz"),
    ("Muhammad Ali Karimov", "Karimov Muhammadali Vali o'g'li"),
    ("Karimova Bibi Maryam", "Каримова Бибимарям"),
    # decoration
    ("🌸 Dilnoza Karimova 🌸", "Karimova Dilnoza"),
    ("Karimova  Dilnoza.", "Karimova Dilnoza"),
    ("Karimova\u00a0Dilnoza", "Karimova Dilnoza"),
    ("Karimova, Dilnoza", "Karimova Dilnoza"),
    ("Karimova_Dilnoza_24", "Karimova Dilnoza"),
    ("\U0001d4d3ilnoza Karimova", "Karimova Dilnoza"),
    # other peoples of the country
    ("Ким Виктория", "Viktoriya Kim"),
    ("Цой Алексей", "Tsoy Aleksey"),
    ("Бердақов Әжинияз", "Berdaqov Ajiniyaz"),
    ("Өтегенов Қуаныш Бахыт улы", "O'tegenov Quanish"),
]

DIFFERENT_PEOPLE = [
    ("Karimova Dilnoza", "Karimov Dilnoza"),
    ("Karimov Nodir", "Karimova Nodira"),
    ("Karimov Aziz", "Karimova Aziza"),
    ("Karimov Hasan", "Karimov Husan"),
    ("Karimova Malika", "Karimova Maliha"),
    ("Karimova Gulnora", "Karimova Gulnoza"),
    ("Karimov Kamol", "Karimova Kamola"),
    ("Karimov Anvar", "Karimov Sardor"),
    ("Karimov Sardor", "Rahimov Sardor"),
    ("Salimov Olim", "Olimov Salim"),
    ("Rustamov Anvar", "Anvarov Rustam"),
    ("Tursunov Bekzod", "Tursunov Behzod"),
    ("Qodirov Jasur", "Kodirov Jasur"),
    ("Yusupov Alisher", "Yusufov Alisher"),
    ("Umarov Sherzod", "Umarov Sherali"),
    ("Karimova Dilnoza", "Karimova Dilnozaxon"),
    ("Karimov Muhammad", "Karimov Muhammadali"),
    ("Nazarov Oybek", "Nazarov Otabek"),
    ("Ibragimova Nigora", "Ibragimova Nargiza"),
    ("Xolmatov Davron", "Xolmatov Davlat"),
    ("Ким Виктория", "Ким Виктор"),
    ("Yo'ldoshev Akmal", "Yo'ldoshev Akrom"),
    ("Ergashev Ilhom", "Ergashev Islom"),
    ("Rajabov Umid", "Rajabova Umida"),
    ("Sobirova Lola", "Sobirova Laylo"),
    ("Toshmatov Eldor", "Eshmatov Eldor"),
    ("Usmonov Farrux", "Usmonov Farhod"),
    ("Azimov Bobur", "Azimov Botir"),
    ("Haydarova Shahnoza", "Haydarova Shahzoda"),
    ("Vohidova Zuhra", "Vohidova Fotima"),
]

# raw -> surname, first name, patronymic, level
PARTS: list[tuple[str, str | None, str | None, str | None, NameLevel]] = [
    # the three sample cards of appendix A
    ("Dilnoza Karimova", "Karimova", "Dilnoza", None, FIRST_LAST),
    ("Жасур", None, "Jasur", None, FIRST_ONLY),
    ("JASUR", None, "Jasur", None, FIRST_ONLY),
    ("malika", None, "Malika", None, FIRST_ONLY),
    ("Karimova Dilnoza", "Karimova", "Dilnoza", None, FIRST_LAST),
    ("Karimova Dilnoza Alisher qizi", "Karimova", "Dilnoza", "Alisher qizi", FULL),
    ("Karimova Dilnoza Alisherqizi", "Karimova", "Dilnoza", "Alisher qizi", FULL),
    ("KARIMOVA DILNOZA ALISHER QIZI", "Karimova", "Dilnoza", "Alisher qizi", FULL),
    ("Karimova Dilnoza Alisher kizi", "Karimova", "Dilnoza", "Alisher qizi", FULL),
    ("Каримова Дилноза Алишер кизи", "Karimova", "Dilnoza", "Alisher qizi", FULL),
    ("Tursunov Bekzod Anvar o'g'li", "Tursunov", "Bekzod", "Anvar o'g'li", FULL),
    ("Tursunov Bekzod Anvar oʻgʻli", "Tursunov", "Bekzod", "Anvar o'g'li", FULL),
    ("Tursunov Bekzod Anvar ugli", "Tursunov", "Bekzod", "Anvar o'g'li", FULL),
    ("Tursunov Bekzod Anvarugli", "Tursunov", "Bekzod", "Anvar o'g'li", FULL),
    ("Tursunov Bekzod Anvaro'g'li", "Tursunov", "Bekzod", "Anvar o'g'li", FULL),
    ("Турсунов Бекзод Анвар ўғли", "Tursunov", "Bekzod", "Anvar o'g'li", FULL),
    ("Турсунов Бекзод Анвар-угли", "Tursunov", "Bekzod", "Anvar o'g'li", FULL),
    ("Турсунов Бекзод Анварович", "Tursunov", "Bekzod", "Anvarovich", FULL),
    ("Rahmonov Ali Vali o'g'li", "Rahmonov", "Ali", "Vali o'g'li", FULL),
    ("Bekzod Anvar o'g'li Tursunov", "Tursunov", "Bekzod", "Anvar o'g'li", FULL),
    ("Dilnoza Alisher qizi", None, "Dilnoza", "Alisher qizi", FIRST_ONLY),
    ("Светлана Петровна", None, "Svetlana", "Petrovna", FIRST_ONLY),
    ("Иванова Мария Сергеевна", "Ivanova", "Mariya", "Sergeyevna", FULL),
    ("Мария Сергеевна Иванова", "Ivanova", "Mariya", "Sergeyevna", FULL),
    ("Ким Виктория", "Kim", "Viktoriya", None, FIRST_LAST),
    ("Нурмухаммедова Гулчехра Шавкатовна", "Nurmuxammedova", "Gulchexra", "Shavkatovna", FULL),
    ("Ҳасанова Малика Акмал қизи", "Hasanova", "Malika", "Akmal qizi", FULL),
    ("Рахматуллаева Дилором Абдуллаевна", "Raxmatullayeva", "Dilorom", "Abdullayevna", FULL),
    ("Достоевский Фёдор Михайлович", "Dostoyevskiy", "Fyodor", "Mixaylovich", FULL),
    ("Шевченко Оксана", "Shevchenko", "Oksana", None, FIRST_LAST),
    ("Оксана Шевченко", "Shevchenko", "Oksana", None, FIRST_LAST),
    ("Sultonzoda Parviz", "Sultonzoda", "Parviz", None, FIRST_LAST),
    ("Parviz Sultonzoda", "Sultonzoda", "Parviz", None, FIRST_LAST),
    ("Shahzoda Karimova", "Karimova", "Shahzoda", None, FIRST_LAST),
    ("Каримова Паризода Рустам қизи", "Karimova", "Parizoda", "Rustam qizi", FULL),
    ("Karimova (Ahmedova) Dilnoza", "Karimova", "Dilnoza", "Ahmedova", FULL),
    ("Dilnoza Karimova-Ahmedova", "Karimova-Ahmedova", "Dilnoza", None, FIRST_LAST),
    ("Өтегенов Қуаныш Бахыт улы", "O'tegenov", "Quanish", "Baxit o'g'li", FULL),
    ("Бердақова Гүлжан Айтбай қызы", "Berdaqova", "Guljan", "Aytbay qizi", FULL),
    # three words without a suffix: the last one is the father's name
    ("Karimova Dilnoza Alisher", "Karimova", "Dilnoza", "Alisher", FULL),
    ("Dilnoza Alisher Karimova", "Karimova", "Dilnoza", "Alisher", FULL),
    # double names
    ("Muhammad Ali", None, "Muhammad Ali", None, FIRST_ONLY),
    ("Abdul Aziz", None, "Abdul Aziz", None, FIRST_ONLY),
    ("Muhammad Karimov", "Karimov", "Muhammad", None, FIRST_LAST),
    ("Karimov Muhammad Ali", "Karimov", "Muhammad Ali", None, FIRST_LAST),
    ("Muhammad Ali Karimov", "Karimov", "Muhammad Ali", None, FIRST_LAST),
    ("Karimov Muhammad Ali Vali o'g'li", "Karimov", "Muhammad Ali", "Vali o'g'li", FULL),
    ("Karimov Muhammad Ali Vali", "Karimov", "Muhammad Ali", "Vali", FULL),
    ("Каримов Мухаммед Али", "Karimov", "Muxammed Ali", None, FIRST_LAST),
    ("Xo'jayev Saidakbarxon", "Xo'jayev", "Saidakbarxon", None, FIRST_LAST),
    ("Анна-Мария Ким", "Kim", "Anna-Mariya", None, FIRST_LAST),
    ("Виктория Ким", "Kim", "Viktoriya", None, FIRST_LAST),
    ("Виктория Сергеевна Пак", "Pak", "Viktoriya", "Sergeyevna", FULL),
    ("Ольга Петровна Мельник", "Melnik", "Olga", "Petrovna", FULL),
    ("Мельник Ольга Петровна", "Melnik", "Olga", "Petrovna", FULL),
    ("Ким Ева", "Kim", "Yeva", None, FIRST_LAST),
    ("Dilnoza xon", None, "Dilnozaxon", None, FIRST_ONLY),
    ("Karimov Sardor bek", "Karimov", "Sardorbek", None, FIRST_LAST),
    ("Karimov Bek", "Karimov", "Bek", None, FIRST_LAST),
    ("Karimov Vali Muhammad Ali o'g'li", "Karimov", "Vali", "Muhammad Ali o'g'li", FULL),
    ("Karimov Muhammad Nur Ali o'g'li", "Karimov", "Muhammad", "Nur Ali o'g'li", FULL),
    ("Muhammad Ali Vali o'g'li", None, "Muhammad Ali", "Vali o'g'li", FIRST_ONLY),
    # only a part of the father's name is there
    ("qizi Karimova Dilnoza", "Karimova", "Dilnoza", None, FIRST_LAST),
    ("Alisher qizi", None, None, "Alisher qizi", NameLevel.NONE),
    ("Анварович", None, "Anvarovich", None, FIRST_ONLY),
    # initials, titles, decoration
    ("Karimova D.", None, "Karimova", None, FIRST_ONLY),
    ("Karimova Dilnoza A.", "Karimova", "Dilnoza", None, FIRST_LAST),
    ("A. Karimova Dilnoza", "Karimova", "Dilnoza", None, FIRST_LAST),
    ("Karimova Sh.", None, "Karimova", None, FIRST_ONLY),
    ("Каримова Ш.Ю.", None, "Karimova", None, FIRST_ONLY),
    ("Karimova Dilnoza Ch.", "Karimova", "Dilnoza", None, FIRST_LAST),
    ("Karimova Dilnoza 1998-yil", "Karimova", "Dilnoza", None, FIRST_LAST),
    ("DilnozaKarimova", "Karimova", "Dilnoza", None, FIRST_LAST),
    ("ШаҳнозаКаримова", "Karimova", "Shahnoza", None, FIRST_LAST),
    ("SardorBek", None, "Sardorbek", None, FIRST_ONLY),
    ("DiLnOzA", None, "Dilnoza", None, FIRST_ONLY),
    ("KarimovA Dilnoza", "Karimova", "Dilnoza", None, FIRST_LAST),
    ("dilnoza opa", None, "Dilnoza", None, FIRST_ONLY),
    ("Ismim Dilnoza", None, "Dilnoza", None, FIRST_ONLY),
    ("Dilnoza 💐💐", None, "Dilnoza", None, FIRST_ONLY),
    ("***Dilnoza***", None, "Dilnoza", None, FIRST_ONLY),
    ("Dilnoza1998", None, "Dilnoza", None, FIRST_ONLY),
    ("'Umar'", None, "Umar", None, FIRST_ONLY),
    ("G'ULOMOV O'KTAM", "G'ulomov", "O'ktam", None, FIRST_LAST),
    ("-Dilnoza-", None, "Dilnoza", None, FIRST_ONLY),
    # a form that insists on a surname gets the first name twice
    ("Dilnoza Dilnoza", None, "Dilnoza", None, FIRST_ONLY),
    ("Дилноза dilnoza", None, "Dilnoza", None, FIRST_ONLY),
    ("Karimova Karimova", None, "Karimova", None, FIRST_ONLY),
    ("Karimov Abdulla Abdulla o'g'li", "Karimov", "Abdulla", "Abdulla o'g'li", FULL),
    ("Umar Umarov", "Umarov", "Umar", None, FIRST_LAST),
    # words around the name are not a surname
    ("Dilnoza qizim uchun", None, "Dilnoza", None, FIRST_ONLY),
    ("Dilnoza singlim", None, "Dilnoza", None, FIRST_ONLY),
    ("Dilnoza opajon", None, "Dilnoza", None, FIRST_ONLY),
    ("Дилноза 24 лет", None, "Dilnoza", None, FIRST_ONLY),
    ("Dilnoza 24 yoshman", None, "Dilnoza", None, FIRST_ONLY),
    ("Dilnoza tel 00 111 22 33", None, "Dilnoza", None, FIRST_ONLY),
    ("Меня зовут Дилноза", None, "Dilnoza", None, FIRST_ONLY),
    ("Имя: Дилноза", None, "Dilnoza", None, FIRST_ONLY),
    ("Assalomu alaykum, ismim Dilnoza Karimova", "Karimova", "Dilnoza", None, FIRST_LAST),
    ("FISH: Karimova Dilnoza", "Karimova", "Dilnoza", None, FIRST_LAST),
    # an initial instead of the father's name
    ("Каримова Дилноза А. қизи", "Karimova", "Dilnoza", None, FIRST_LAST),
    ("Karimov Sardor A.o'g'li", "Karimov", "Sardor", None, FIRST_LAST),
    ("Karimova Dilnoza Alisher q.", "Karimova", "Dilnoza", "Alisher", FULL),
]

NO_NAME = [
    None,
    "",
    "   ",
    "💐",
    "...",
    "123",
    "-",
    "A.",
    "test",
    "ism",
    "yo'q",
    "张伟",
    "محمد",
    "'",
    "' - '",
    "qizi",
]

# --- likeness ---

SAME_SCORE = [
    ("Karimova Dilnoza", "Каримова Дилноза Алишер қизи"),
    ("Karimova Dilnoza", "Dilnoza Karimova"),
    ("KARIMOVA DILNOZA", "каримова дилноза"),
    ("Xasanov Jasur", "Ҳасанов Жасур"),
    ("Aliyev Vali", "Алиев Вали"),
    ("G'ulomov Otabek", "Gulomov Otabek"),
    ("Mo'minova Nodira", "Muminova Nodira"),
    ("Yo'ldoshev Sherzod", "Yuldoshev Sherzod"),
    ("Xo'jayev Muhammad Ali", "Ho'jaev Muxammadali"),
    ("Abdullayev Sardor", "Abdulaev Sardor"),
    ("Djurayev Jahongir", "Жўраев Жаҳонгир"),
    # the same father in another form
    ("Tursunov Bekzod Anvar o'g'li", "Турсунов Бекзод Анварович"),
    ("Tursunov Bekzod Anvar o'g'li", "Tursunov Bekzod Anvarugli"),
    ("Tursunov Bekzod Anvar o'g'li", "Tursunov Bekzod Anvar"),
    ("Tursunov Bekzod Anvar o'g'li", "Tursunov Bekzod Anvarjon o'g'li"),
    ("Tursunov Bekzod Vali o'g'li", "Турсунов Бекзод Валиевич"),
    ("Tursunov Bekzod Ali o'g'li", "Турсунов Бекзод Алиевич"),
    ("Tursunov Bekzod Ali o'g'li", "Tursunov Bekzod Alijon o'g'li"),
    ("Tursunov Bekzod Eshboy o'g'li", "Турсунов Бекзод Эшбоевич"),
    ("Tursunova Nodira Abdulla qizi", "Турсунова Нодира Абдуллаевна"),
    ("Tursunova Nodira Qodir qizi", "Турсунова Нодира Кадировна"),
    ("Tursunova Nodira To'ra qizi", "Турсунова Нодира Тураевна"),
    ("Иванова Мария Сергеевна", "Ivanova Mariya Sergeevna"),
    # one of them does not tell the father's name
    ("Tursunov Bekzod Anvar o'g'li", "Tursunov Bekzod"),
]

CARELESS: list[tuple[str, str, float]] = [
    # one wrong, missing, extra or displaced letter; the first one is S14 of appendix C
    ("Karimiva Dilnoza", "Каримова Дилноза", 0.92),
    ("Karimova Dilniza", "Karimova Dilnoza", 0.92),
    ("Dilnoza Karimava", "Karimova Dilnoza", 0.94),
    ("Dilnoza Karimiva", "Karimova Dilnoza", 0.92),
    ("Tursunv Bekzod", "Tursunov Bekzod", 0.92),
    ("Tursunovv Bekzdo", "Tursunov Bekzod", 0.92),
    ("Tursuunov Bekzood", "Tursunov Bekzod", 1.0),
    ("Rahimova Shaxnzoa", "Rahimova Shahnoza", 0.92),
    ("Rahimova Shahnozsa", "Rahimova Shahnoza", 0.92),
    ("Abdullaye Sardor", "Abdullayev Sardor", 0.92),
    ("Toshmatov Temur", "Toshmatov Timur", 0.92),
    ("Raximova Feruza", "Rahimova Firuza", 0.92),
    # the feminine ending of the surname
    ("Karimov Dilnoza", "Karimova Dilnoza", 0.89),
    ("Каримов Дилноза", "Karimova Dilnoza Alisher qizi", 0.89),
    ("Abdullayev Malika", "Abdullayeva Malika", 0.89),
    # affectionate and shortened first names
    ("Karimova Dilnoza", "Karimova Dilnozaxon", 0.89),
    ("Karimova Dilnoza", "Karimova Dilnoza xon", 0.89),
    ("Karimov Sardor", "Karimov Sardorbek", 0.89),
    ("Karimov Umid", "Karimov Umidjon", 0.89),
    ("Karimov Habib", "Karimov Habibbek", 0.89),
    ("Karimov Siroj", "Karimov Sirojiddin", 0.89),
    # consonants that sound alike
    ("Yusupov Alisher", "Yusufov Alisher", 0.89),
    ("Rajapov Alisher", "Rajabov Alisher", 0.89),
    ("Rajabov Murot", "Rajabov Murod", 0.89),
    ("Karimova Nargis", "Karimova Nargiz", 0.89),
    # Russian spelling of Uzbek names, also of the whole name at once
    ("Qodirov Jasur", "Kodirov Jasur", 0.94),
    ("Qodirov Jasur", "Кадыров Жасур", 0.94),
    ("Qurbonova Gulnora", "Курбанова Гульнара", 0.94),
    ("Sodiqov Doniyor", "Садиков Данияр", 0.94),
    ("Yo'ldosheva Nodira", "Юлдашева Надира", 0.94),
    ("G'ulomova Mavluda", "Гулямова Мавлюда", 0.94),
    ("Ibrohimov Odil", "Ибрагимов Адиль", 0.94),
    ("Boboyev Hasan", "Бабаев Гасан", 0.94),
    ("Toshmatov Obid", "Ташматов Абид", 0.94),
    # equal names with different fathers
    ("Karimova Dilnoza Alisher qizi", "Karimova Dilnoza Rustam qizi", 0.93),
    ("Karimov Vali Ali o'g'li", "Каримов Вали Собирович", 0.93),
    # a slip, but the same father
    ("Karimiva Dilnoza Alisher qizi", "Каримова Дилноза Алишеровна", 0.94),
    ("Karimov Dilnoza Alisher qizi", "Karimova Dilnoza Alisher qizi", 0.91),
    ("Qodirov Jasur Anvar o'g'li", "Кадыров Жасур Анварович", 0.94),
]

OTHER_PERSON = [
    ("Karimova Dilnoza", "Karimova Dilfuza"),
    ("Karimova Gulnora", "Karimova Gulnoza"),
    ("Karimova Malika", "Karimova Maliha"),
    ("Karimov Nodir", "Karimova Nodira"),
    ("Karimova Nodir", "Karimova Nodira"),
    ("Karimov Aziz", "Karimova Aziza"),
    ("Aliyev Vali", "Valiyev Ali"),
    ("Salimov Olim", "Olimov Salim"),
    ("Karimov Anvar", "Rahimov Anvar"),
    ("Karimov Anvar", "Karimov Sardor"),
    # in a short name another vowel is another name
    ("Karimova Asal", "Karimova Asil"),
    ("Karimova Lola", "Karimova Lila"),
    ("Alimov Jasur", "Salimov Jasur"),
    ("Alimov Jasur", "Halimov Jasur"),
    ("Toshmatov Jasur", "Eshmatov Jasur"),
    ("Umarov Sherzod", "Umarov Sherali"),
    ("Umarov Farrux", "Umarov Farhod"),
    ("Umarov Ali", "Umarov Vali"),
    ("Umarov Islom", "Umarov Ilhom"),
    # brothers and sisters: the surname and the father are the same, one letter differs
    ("Karimov Hasan Vali o'g'li", "Karimov Husan Vali o'g'li"),
    ("Karimov Hasanboy", "Karimov Husanboy"),
    ("Umarov Akrom Vali o'g'li", "Umarov Ikrom Vali o'g'li"),
    ("Umarov Jamol", "Umarov Jamil"),
    ("Umarov Aktam", "Umarov O'ktam"),
    ("Umarov Zafar", "Umarov Safar"),
    ("Umarov Behzod", "Umarov Begzod"),
    ("Umarov Behzod", "Umarov Bekzod"),
    ("Umarova Kamola", "Umarova Kamila"),
    ("Umarova Samira", "Umarova Zamira"),
    ("Umarova Karima", "Umarova Karina"),
    ("Umarova Zuhra", "Umarova Zahro"),
    # surnames one letter apart
    ("Hasanov Anvar", "Husanov Anvar"),
    ("Akromov Anvar", "Ikromov Anvar"),
    ("Akromov Anvar", "Karomov Anvar"),
    ("Nazarov Anvar", "Nazirov Anvar"),
    ("Sharipov Anvar", "Sharopov Anvar"),
    ("Azimov Anvar", "Azamov Anvar"),
    ("Siddiqov Anvar", "Sodiqov Anvar"),
    ("Aliyev Anvar", "Allayev Anvar"),
    # slips in both words, or a slip and another father
    ("Karimiva Dilniza", "Karimova Dilnoza"),
    ("Karimov Dilnozaxon", "Karimova Dilnoza"),
    ("Karimiva Dilnoza Alisher qizi", "Karimova Dilnoza Rustam qizi"),
    ("Qodirov Jasur Anvar o'g'li", "Кадыров Жасур Собирович"),
    ("Karimova Sevara", "Karimova Sevinch"),
    ("Pak Viktor", "Pak Viktoriya"),
]


def score(a: str, b: str) -> float:
    return name_similarity(parse_name(a), parse_name(b))


def parts(name: ParsedName) -> tuple[str | None, str | None, str | None, NameLevel]:
    return name.last, name.first, name.middle, name.level


@pytest.mark.parametrize(("a", "b", "equal"), TZ_TABLE_B)
def test_tz_appendix_b(a: str, b: str, equal: bool) -> None:
    assert same_person_key(parse_name(a), parse_name(b)) is equal
    assert (parse_name(a).key == parse_name(b).key) is equal


@pytest.mark.parametrize(("a", "b"), SAME_PERSON)
def test_same_person_written_differently(a: str, b: str) -> None:
    assert parse_name(a).key == parse_name(b).key
    assert same_person_key(parse_name(a), parse_name(b))


@pytest.mark.parametrize(("a", "b"), DIFFERENT_PEOPLE)
def test_other_names_have_other_keys(a: str, b: str) -> None:
    assert parse_name(a).key != parse_name(b).key
    assert not same_person_key(parse_name(a), parse_name(b))


@pytest.mark.parametrize(("raw", "last", "first", "middle", "level"), PARTS)
def test_parts(raw: str, last: str | None, first: str | None, middle: str | None, level: NameLevel) -> None:
    name = parse_name(raw)
    assert parts(name) == (last, first, middle, level)
    assert name.full_name == " ".join(filter(None, (last, first, middle)))


@pytest.mark.parametrize(
    "patronymic",
    """Anvar_o'g'li Anvar_oʻg‘li Anvar_ogli Anvar_ugli Anvar_qizi Anvar_kizi Анвар_ўғли Анвар_угли Анвар_қизи
    Анвар_кизи Анвар_улы Анвар_қызы Anvarovich Anvarevich Anvarovna Anvarevna Анварович Анваревич Анваровна
    Анваревна Anvarogli Anvarqizi""".split(),  # noqa: SIM905
)
def test_every_patronymic_ending_of_the_tz(patronymic: str) -> None:
    for text in (
        f"Karimov Vali {patronymic}",
        f"Vali {patronymic} Karimov",
        f"KARIMOV VALI {patronymic.upper()}",
    ):
        name = parse_name(text.replace("_", " "))
        assert (name.key, name.middle_key, name.level) == ("karimuv vali", "anvar", FULL)


@pytest.mark.parametrize("raw", NO_NAME)
def test_text_without_a_name(raw: str | None) -> None:
    name = parse_name(raw)
    assert parts(name) == (None, None, None, NameLevel.NONE)
    assert (name.key, name.full_name) == ("", "")
    assert not name.has_surname


@pytest.mark.parametrize(("a", "b"), SAME_SCORE)
def test_likeness_of_the_same_name(a: str, b: str) -> None:
    assert score(a, b) == score(b, a) == 1.0


@pytest.mark.parametrize(("a", "b", "expected"), CARELESS)
def test_likeness_of_a_careless_form(a: str, b: str, expected: float) -> None:
    assert score(a, b) == score(b, a) == pytest.approx(expected)


@pytest.mark.parametrize(("a", "b"), OTHER_PERSON)
def test_likeness_of_different_people(a: str, b: str) -> None:
    assert score(a, b) == score(b, a) < 0.85


def forms(word: str) -> set[str]:
    """The word, its beginning, and the word without any one of its letters."""
    return {word, f"{word[:3]}*", *(word[:i] + word[i + 1 :] for i in range(len(word)))}


def have_common_trait(a: ParsedName, b: ParsedName) -> bool:
    """What `name_similarity` promises to the candidate search of the matching engine."""
    drop_vowels = str.maketrans("hq", "gk", "aeiu")
    if sorted((a.last_key.translate(drop_vowels), a.first_key.translate(drop_vowels))) == sorted(
        (b.last_key.translate(drop_vowels), b.first_key.translate(drop_vowels))
    ):
        return True
    return any(
        word == other and forms(rest) & forms(other_rest)
        for word, rest in ((a.last_key, a.first_key), (a.first_key, a.last_key))
        for other, other_rest in ((b.last_key, b.first_key), (b.first_key, b.last_key))
    )


@pytest.mark.parametrize(("a", "b"), [*SAME_SCORE, *((a, b) for a, b, _ in CARELESS)])
def test_alike_names_have_a_common_trait(a: str, b: str) -> None:
    assert have_common_trait(parse_name(a), parse_name(b))


def test_likeness_of_random_slips() -> None:
    """Symmetric, never above 1, and a common trait whenever the names count as alike."""
    rng = random.Random(4061)
    factory = PeopleFactory(rng, [1.0])
    alike = 0
    for _ in range(3_000):
        person = factory.person()
        text = f"{person.last} {person.first}"
        i = rng.randrange(len(text))
        slip = text[:i] + rng.choice(("", rng.choice("abdeghiklmnoqrstuz"), text[i] * 2)) + text[i + 1 :]
        a, b = parse_name(text), parse_name(slip)
        likeness = name_similarity(a, b)
        assert likeness == name_similarity(b, a)
        assert 0.0 <= likeness <= 1.0
        if likeness >= 0.85:
            alike += 1
            assert have_common_trait(a, b), slip
    assert alike > 1_000


@pytest.mark.parametrize(("a", "b"), [("Dilnoza", "Karimova Dilnoza"), ("Dilnoza", "Dilnoza"), ("", "")])
def test_likeness_needs_two_surnames(a: str, b: str) -> None:
    assert score(a, b) == 0.0
    assert not same_person_key(parse_name(a), parse_name(b))


def test_word_order_does_not_change_the_key() -> None:
    rng = random.Random(713)
    letters = "abdefghijklmnopqrstuvxyz"
    for _ in range(3_000):
        surname = "".join(rng.choices(letters, k=rng.randrange(2, 9))) + rng.choice(
            ("ov", "ev", "ova", "yeva")
        )
        first = rng.choice(FEMALE + MALE)
        straight, turned = parse_name(f"{surname} {first}"), parse_name(f"{first} {surname}")
        assert straight.key == turned.key
        assert (straight.last, straight.first) == (turned.last, turned.first)
        assert name_similarity(straight, turned) == 1.0


def test_invented_people_are_recognised_in_every_style() -> None:
    rng = random.Random(20261222)
    factory = PeopleFactory(rng, [1.0])
    for _ in range(1_000):
        person = factory.person()
        official = parse_name(person.official_name)
        assert parts(official) == (person.last, person.first, person.patronymic, FULL)
        for text in (
            f"{person.first} {person.last}",
            person.official_name.upper(),
            person.official_name.lower(),
            to_cyrillic(person.official_name),
            to_cyrillic(f"{person.first} {person.last}").upper(),
        ):
            assert parse_name(text).key == official.key, text
            assert name_similarity(parse_name(text), official) == 1.0, text


def test_different_invented_people_are_never_taken_for_one() -> None:
    """All invented surnames with one first name, all first names with one surname."""
    people = [parse_name(f"{surname} Anvar") for surname in SURNAMES]
    people += [parse_name(f"Toshmatov {first}") for first in sorted({*FEMALE, *MALE} - {"Anvar"})]
    alike = {
        (a.full_name, b.full_name)
        for i, a in enumerate(people)
        for b in people[:i]
        if name_similarity(a, b) >= 0.85
    }
    assert alike == {("Nurmatov Anvar", "Normatov Anvar")}  # o = u by the rule of TZ 4.4


@pytest.mark.parametrize(
    "raw", ["qizi " * 50_000, "a" * 100_000, "Dilnoza " * 20_000, "x'" * 50_000 + "qizi"]
)
def test_very_long_text(raw: str) -> None:
    assert parse_name(raw).raw == raw.strip()


def test_random_unicode_never_fails() -> None:
    rng = random.Random(1508)
    for _ in range(4_000):
        chars = [chr(rng.choice((rng.randrange(0x500), rng.randrange(0x110000)))) for _ in range(15)]
        raw = "".join(char for char in chars if unicodedata.category(char) != "Cs")
        name = parse_name(raw)
        assert (name.level == NameLevel.NONE) == (name.full_name == "") == (name.key == ""), ascii(raw)
        assert name.key.replace(" ", "").isascii(), ascii(raw)
        assert fold_word(fold_word(raw)) == fold_word(raw), ascii(raw)
