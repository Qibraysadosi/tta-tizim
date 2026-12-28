"""What the invented training centre teaches and where its leads come from, with the spellings people use."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CourseInfo:
    name: str
    direction: str  # as written in the voucher system (Cyrillic)
    spellings: tuple[str, ...]
    weight: float
    ad_name: str


@dataclass(frozen=True, slots=True)
class DistrictInfo:
    name: str
    cyrillic: str
    spellings: tuple[str, ...]
    weight: float


COURSES = (
    CourseInfo("Massaj", "Массаж", ("Massaj", "massaj", "Массаж", "massaj kursi", "MASSAJ"), 22, "Massaj"),
    CourseInfo(
        "Kompyuter savodxonligi",
        "Компьютер саводхонлиги",
        ("Kompyuter savodxonligi", "komp savodxonlik", "kompyuter", "Компьютер", "kampyuter savodxonligi"),
        18,
        "Kompyuter",
    ),
    CourseInfo(
        "Buxgalteriya",
        "Бухгалтерия ҳисоби",
        ("Buxgalteriya", "buxgalter", "Бухгалтерия", "1C buxgalteriya"),
        14,
        "Buxgalteriya",
    ),
    CourseInfo("Vizaj", "Визажист", ("Vizaj", "vizajist", "Визаж", "makiyaj"), 11, "Vizaj"),
    CourseInfo(
        "Videomontaj va mobilografiya",
        "Видеомонтаж",
        ("videomontaj", "Mobilografiya", "montaj", "Видеомонтаж", "mobilograf"),
        10,
        "Mobilografiya",
    ),
    CourseInfo("SMM", "SMM мутахассиси", ("SMM", "smm", "СММ", "smm kursi"), 8, "SMM"),
    CourseInfo(
        "Tikuvchilik",
        "Тикувчилик",
        ("Tikuvchilik", "tikuvchi", "Тикувчилик", "bichish tikish"),
        8,
        "Tikuvchilik",
    ),
    CourseInfo("Pazandachilik", "Ошпаз", ("Pazandachilik", "oshpaz", "Повар", "pazanda"), 5, "Pazandachilik"),
    CourseInfo(
        "Elektromontyor", "Электромонтёр", ("Elektromontyor", "elektrik", "Электрик"), 4, "Elektromontyor"
    ),
)

DISTRICTS = (
    DistrictInfo(
        "Yashnobod", "Яшнобод тумани", ("Yashnobod", "yashnabod", "Яшнобод", "Yashnobod tumani"), 14
    ),
    DistrictInfo(
        "Mirzo Ulug'bek",
        "Мирзо Улуғбек тумани",
        ("Mirzo Ulug'bek", "mirzo ulugbek", "M.Ulug'bek", "Мирзо Улугбек"),
        10,
    ),
    DistrictInfo("Yunusobod", "Юнусобод тумани", ("Yunusobod", "yunusabad", "Юнусобод", "yunusobod t"), 9),
    DistrictInfo(
        "Chilonzor", "Чилонзор тумани", ("Chilonzor", "chilonzor t", "Чиланзар", "Chilonzor tumani"), 9
    ),
    DistrictInfo("Sergeli", "Сергели тумани", ("Sergeli", "sergeli tumani", "Сергели"), 7),
    DistrictInfo("Qibray", "Қибрай тумани", ("Qibray", "qibray tumani", "Кибрай", "Qibray t"), 8),
    DistrictInfo("Mirobod", "Миробод тумани", ("Mirobod", "mirabad", "Миробод"), 5),
    DistrictInfo("Olmazor", "Олмазор тумани", ("Olmazor", "olmazor t", "Алмазар"), 6),
    DistrictInfo("Shayxontohur", "Шайхонтоҳур тумани", ("Shayxontohur", "shayhontohur", "Шайхантахур"), 6),
    DistrictInfo("Uchtepa", "Учтепа тумани", ("Uchtepa", "uchtepa tumani", "Учтепа"), 5),
    DistrictInfo("Yakkasaroy", "Яккасарой тумани", ("Yakkasaroy", "yakkasaroy t", "Яккасарай"), 4),
    DistrictInfo("Bektemir", "Бектемир тумани", ("Bektemir", "bektemir", "Бектемир"), 4),
    DistrictInfo("Yangihayot", "Янгиҳаёт тумани", ("Yangihayot", "yangi hayot", "Янгихаёт"), 4),
    DistrictInfo("Zangiota", "Зангиота тумани", ("Zangiota", "zangiota tumani", "Зангиата"), 5),
    DistrictInfo("O'rtachirchiq", "Ўртачирчиқ тумани", ("O'rtachirchiq", "urta chirchiq", "Уртачирчик"), 3),
    DistrictInfo("Yuqorichirchiq", "Юқоричирчиқ тумани", ("Yuqorichirchiq", "yuqori chirchiq"), 2),
    DistrictInfo("Quyichirchiq", "Қуйичирчиқ тумани", ("Quyichirchiq", "quyi chirchiq"), 2),
    DistrictInfo("Bo'stonliq", "Бўстонлиқ тумани", ("Bo'stonliq", "bostonliq", "Бостанлык"), 2),
    DistrictInfo("Parkent", "Паркент тумани", ("Parkent", "parkent tumani", "Паркент"), 2),
    DistrictInfo("Piskent", "Пискент тумани", ("Piskent", "piskent"), 1),
    DistrictInfo("Chinoz", "Чиноз тумани", ("Chinoz", "chinoz t"), 1),
    DistrictInfo("Oqqo'rg'on", "Оққўрғон тумани", ("Oqqo'rg'on", "oqqurgon"), 1),
    DistrictInfo("Bo'ka", "Бўка тумани", ("Bo'ka", "buka tumani"), 1),
    DistrictInfo("Chirchiq shahri", "Чирчиқ шаҳри", ("Chirchiq", "chirchiq shahri", "Чирчик"), 4),
    DistrictInfo("Olmaliq shahri", "Олмалиқ шаҳри", ("Olmaliq", "olmaliq sh"), 2),
    DistrictInfo("Angren shahri", "Ангрен шаҳри", ("Angren", "angren shahri", "Ангрен"), 2),
    DistrictInfo("Yangiyo'l shahri", "Янгийўл шаҳри", ("Yangiyo'l shahri", "yangiyul shahar"), 2),
    DistrictInfo("Nurafshon shahri", "Нурафшон шаҳри", ("Nurafshon", "nurafshon sh"), 1),
)

OPERATORS = (
    # displayed name, username, share of calls, talent for convincing, median answer time in minutes
    ("Aziza", "sinov_aziza", 14, 0.42, 14),
    ("Malika Call", "sinov_malika", 13, 0.38, 18),
    ("Sardor", "sinov_sardor", 11, 0.33, 25),
    ("Nodira", "sinov_nodira", 11, 0.45, 12),
    ("Jasur", "sinov_jasur", 9, 0.30, 35),
    ("Feruza", "sinov_feruza", 9, 0.36, 22),
    ("Kamola", "sinov_kamola", 8, 0.40, 20),
    ("Bekzod", "sinov_bekzod", 7, 0.28, 48),
    ("Sevara", "sinov_sevara", 6, 0.39, 28),
    ("Otabek", None, 5, 0.31, 40),
    ("Dildora", "sinov_dildora", 4, 0.35, 55),
    ("Zarina", "sinov_zarina", 3, 0.34, 70),
)

OUR_NAME = "Тошкент таълим академияси"
OTHER_INSTITUTIONS = ("«Намуна касб маркази» НТМ", "«Билим ва ҳунар» ўқув маркази")

COMMENTS = {
    "kotarmadi": (
        "ko'tarmadi",
        "2 marta qildim, ko'tarmadi",
        "telefon o'chiq",
        "band, keyin qilaman",
        "javob bermadi",
    ),
    "keladi": (
        "ertaga keladi",
        "dushanba kuni keladi",
        "keladi, manzil yubordim",
        "bugun 15:00 da keladi",
        "albatta kelaman dedi",
    ),
    "rad_etdi": (
        "uzoqlik qilarkan",
        "vaqti yo'q ekan",
        "ishga kirib ketibdi",
        "pullik deb o'ylagan, kerak emas dedi",
        "boshqa joyda o'qiyapti",
        "qiziqmayapti",
        "eri ruxsat bermabdi",
    ),
    "raqam_yoq": ("raqam noto'g'ri", "bunday raqam yo'q", "boshqa odam chiqdi"),
    "oylayapti": (
        "o'ylab ko'radi",
        "Telegram'dan yozaman dedi",
        "oilasi bilan maslahatlashadi",
        "keyingi oy boshlamoqchi",
    ),
}

EMOJI = {"kotarmadi": "🆒", "keladi": "👍", "rad_etdi": "👎", "raqam_yoq": "💔", "oylayapti": "🤝"}

NOT_CARDS = (
    "Assalomu alaykum hammaga! Ertaga soat 10:00 da yig'ilish bor.",
    "🔥 Yangi guruhlar ochildi! Do'stlaringizga ham ulashing.",
    "Hamkasblar, hisobotni bugun kechgacha topshiramiz",
    "https://example.com/yangilik",
    "Test xabar, e'tibor bermang",
)

# Posts about leads that no program can take apart.
UNREADABLE = (
    "🆕 YANGI ARIZA",
    "YANGI ARIZA\n\nMa'lumot kelmadi, saytdagi formani tekshiring",
    "Holat: xato\nSabab: forma bo'sh yuborilgan\nKod: 502",
    "Bir opa qo'ng'iroq qilib, singlisi qachon kelsa bo'lishini so'radi, raqami {phone}, ertaga gaplashamiz",
    "{phone} dan yozishdi, lekin ismini ham, nimaga qiziqqanini ham aytmadi, telefonini keyin yoqarkan",
)
