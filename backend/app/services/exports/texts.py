"""Every word of the generated documents: Uzbek in the Latin script, with the plain apostrophe.

The words are those of the panel and of docs/KORSATKICHLAR.md, because one number must not have two names.
For another language this is the only module to translate.
"""

from __future__ import annotations

from app.models.enums import LeadStatus, MatchFlag, MatchRule
from app.services.metrics.ads import NoSpend
from app.services.metrics.funnel import Stage

DASH = "—"  # what cannot be told; a real zero is 0 (TZ 4.7)

# ------------------------------------------------------------------------------------ dates, units, amounts
MONTHS = (
    "yanvar",
    "fevral",
    "mart",
    "aprel",
    "may",
    "iyun",
    "iyul",
    "avgust",
    "sentabr",
    "oktabr",
    "noyabr",
    "dekabr",
)
WEEKDAYS = ("dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba", "yakshanba")
MONTH = "{year}-yil {month}"
YEAR = "{year}-yil"
DAY = "{day}-{month}"

MINUTE, HOUR, DAY_UNIT = "daqiqa", "soat", "kun"
UNDER_A_MINUTE = "1 daqiqadan kam"
CURRENCIES = {"UZS": "so'm", "USD": "$", "EUR": "€", "RUB": "₽"}
POINTS = "punkt"

# ----------------------------------------------------------------------------------------------- indicators
LEADS = "Lidlar"
PERSONS = "Odamlar"
FIRST_TIME = "Birinchi arizalar"
PROCESSED = "Ishlov berilgan lidlar"
PROCESSED_SHARE = "Ishlov berilgan ulush"
NEGLECTED = "Qarovsiz lidlar"
STATUSES = "Holatlar taqsimoti"
RESPONSE = "Birinchi javob vaqti"
VOUCHERS = "Vaucher tizimi"
IN_VOUCHER = "Vaucher tizimida bor"
COVERAGE = "Vaucher qamrovi"
TO_CHECK = "Shundan «tekshirib ko'ring»"
SEVERAL = "Shundan «bir nechta nomzod»"
ADS = "Reklama"
SPEND = "Sarf"
PER_LEAD = "Bitta lid narxi"
PER_KELADI = "Bitta «keladi» narxi"
PER_VOUCHER = "Bitta vaucher narxi"
STUDENTS = "O'quvchilar"
NOT_ADMITTED = "Imtihonga qo'yilmaydiganlar"
AT_RISK = "Xavf ostidagilar"
IMPOSSIBLE = "Xavf ostida: imkonsiz"
PACE = "Xavf ostida: shu sur'atda yetmaydi"

# From the best result to the worst, as everywhere in the panel.
STATUS_NAMES: dict[LeadStatus | None, str] = {
    LeadStatus.KELADI: "Keladi",
    LeadStatus.OYLAYAPTI: "O'ylayapti",
    LeadStatus.KOTARMADI: "Ko'tarmadi",
    LeadStatus.RAD_ETDI: "Rad etdi",
    LeadStatus.RAQAM_YOQ: "Raqam yo'q",
    None: "Holatsiz",
}
STAGES = {
    Stage.LEAD: "Lid",
    Stage.PROCESSED: "Ishlov berildi",
    Stage.KELADI: "Keladi",
    Stage.VOUCHER: "Vaucher tizimida bor",
    Stage.STUDYING: "O'qiyapti yoki tugatgan",
    Stage.FINISHED: "Tugatgan",
}
NO_SPEND = {
    NoSpend.NO_DATA: "Bu davrdagi reklama sarfi haqida ma'lumot yo'q.",
    NoSpend.LEADS_NOT_LOADED: "Bu davr lidlari hali yuklanmagan, shuning uchun reklama narxi hisoblanmadi.",
    NoSpend.NOT_ATTRIBUTABLE: "Reklama sarfini tanlangan filtr bo'yicha ajratib bo'lmaydi.",
}

UNKNOWN_COURSE = "Tanilmagan kurs"
UNKNOWN_DISTRICT = "Tanilmagan tuman"
UNKNOWN_OPERATOR = "Noma'lum operator"

# ------------------------------------------------------------------------------------------------- headings
ORGANIZATION = "Toshkent ta'lim akademiyasi"  # until the dictionaries are filled
WEEKLY = "Haftalik hisobot"
MONTHLY = "Oylik hisobot"
PERIOD = "Davr: {period}"
PREVIOUS_PERIOD = "Oldingi davr: {period}"
AS_OF = "Ma'lumot holati: {moment}"
CREATED = "Hisobot tuzilgan vaqt: {moment}"
FILTERS = "Filtrlar: {filters}"
FILTER_COURSE = "kurs — {names}"
FILTER_DISTRICT = "tuman — {names}"
FILTER_SOURCE = "manba — {names}"
FILTER_OPERATOR = "operator — {names}"
NOT_COMPLETE = "Davr hali to'liq emas: raqamlar o'zgaradi."
NOTHING_ARRIVED = "Bu davrda lid kelmagan yoki ma'lumot hali yuklanmagan."
NOTHING_DONE = "Bu davrda operatorlar ishi haqida ma'lumot yo'q."
NO_WORK = "Muhokama guruhi tarixi hali yuklanmagan, shuning uchun operatorlar ishi haqida ma'lumot yo'q."
ANSWERS_UNTIL = (
    "Reaksiya va izohlar {moment} gacha yuklangan, shuning uchun yana {count} ta lidga javob berilgani "
    f"noma'lum. Ular «{NEGLECTED}» ga kirmaydi."
)

# ------------------------------------------------------------------------------- weekly and monthly report
SHEET_SUMMARY = "Xulosa"
SHEET_DAYS = "Kunlar"
SHEET_OPERATORS = "Operatorlar"
SHEET_COURSES = "Kurslar"
SHEET_DISTRICTS = "Tumanlar"
SHEET_FUNNEL = "Voronka"
SHEET_COVERAGE = "Vaucher qamrovi"

INDICATOR = "Ko'rsatkich"
LEADS_SECTION = "Lidlar va ishlov berish"
THIS_PERIOD = "Shu davr"
BEFORE = "Oldingi davr"
CHANGE = "O'zgarish"
DAY_COLUMN = "Sana"
WEEKDAY = "Hafta kuni"
COURSE = "Kurs"
DISTRICT = "Tuman"
REGION = "Viloyat"
OPERATOR = "Operator"
TOTAL = "Jami"
SPEND_IN = "Reklama sarfi, {currency}"
NEGLECTED_SINCE = "{hours} ish soatidan beri javobsiz"
NEGLECTED_LONG = f"{NEGLECTED} ({NEGLECTED_SINCE})"
MEDIAN, P90, AVERAGE = "Mediana", "90-persentil", "O'rtacha"
WORKING_TIME = "ish vaqtida"
CALENDAR_TIME = "kalendar bo'yicha"
RESPONSE_IN = "{measure}, {time} (soat:daqiqa)"
ANSWERED = "Javob vaqti ma'lum lidlar"
RESPONSE_GROUP = "Javob vaqti, {time}"
HANDLED = "Ishlov bergan lidlari"
COMMENTS = "Izohlar"
FIRST_ANSWERS = "Birinchi javob bergan lidlari"
STAGE = "Bosqich"
REACHED = "Soni"
DIRECT = "O'z soni"
STEP_SHARE = "Qadam konversiyasi"
TOTAL_SHARE = "Umumiy konversiya"
COURSE_OR_DISTRICT = "Kurs yoki tuman"
COURSE_OR_SOURCE = "Kurs yoki manba"
SOURCES = "Manbalar"
CHART_DAYS = "Lidlar kunlar bo'yicha"
CHART_COURSES = "Lidlar kurslar bo'yicha"
CHART_FUNNEL = "Har bosqichga yetgan lidlar"

NOT_COMPARED = "Davr hali to'liq emas, shuning uchun oldingi davr bilan solishtirilmadi."
ADS_PARTLY = "Reklama ({period} bo'yicha)"
ADS_NOTE = (
    "Reklama hisobi {period} bo'yicha: davrning boshqa kunlari uchun reklama fayli yoki lidlar yuklanmagan."
)
ADS_NOTE_BEFORE = "Oldingi davrning reklama hisobi {period} bo'yicha."
EXAM_NOTE = "O'quvchilar soni hozirgi holat bo'yicha: oxirgi {days} kunda darsi bo'lgan guruhlar."
EXAM_COURSE_ONLY = "Bu songa filtrlardan faqat kurs ta'sir qiladi."
OPERATORS_NOTES = (
    "Bu varaqda ish qaysi kuni qilingani hisobga olinadi, lid qachon kelgani emas.",
    "Ikki operator ishlagan lid ikkalasida ham sanaladi, «Jami» qatorida esa bir marta.",
    "Javob vaqti soat:daqiqa ko'rinishida; u lidga birinchi bo'lib javob bergan operatorga yoziladi.",
)
DAYS_NOTE = "Holatlar lidning hozirgi holati bo'yicha, lid esa o'zi kelgan kunda sanaladi."
PERSONS_NOTE = "Bitta odam bir nechta qatorda sanalishi mumkin: odamlar sonini qo'shib chiqmang."
FUNNEL_NOTES = (
    "Soni — shu yoki undan keyingi bosqichga yetgan lidlar. O'z soni — aynan shu bosqich shartiga moslari.",
    "Vaucher tizimida bor lid «Keladi» belgisi qo'yilmagan bo'lsa ham shu bosqichdan o'tgan sanaladi.",
)
OPERATOR_FILTER_NOTE = (
    "Operator tanlanganda ishlov berilgan ulush va qarovsiz lidlar hisoblanmaydi: "
    "tegilmagan lid hech bir operatorniki emas."
)
NO_VOUCHER_LIST = "Vaucher ro'yxati hali yuklanmagan."

# ----------------------------------------------------------------------------------------- the list of leads
NUMBER = "№"
RECEIVED = "Kelgan vaqti"
FULL_NAME = "F.I.Sh."
PHONE = "Telefon"
AGE = "Yosh"
SOURCE = "Manba"
STATUS = "Holat"
FIRST_ANSWER = "Birinchi javob"  # the moment; how long the person waited is called RESPONSE
COMMENTS_COUNT = "Izohlar soni"

# ------------------------------------------------------------------- is this person in the voucher system?
MATCHING = "Vaucher solishtirish"
ANSWER = "Bor / yo'q"
RULE = "Qoida"
MARK = "Belgi"
FOUND, NOT_FOUND = "bor", "yo'q"
COMPARED = {  # what a rule has compared, for readers who do not know its code
    MatchRule.Q1: "ism-familiya",
    MatchRule.Q2A: "ism va telefon",
    MatchRule.Q2B: "yagona ism",
    MatchRule.Q3: "ism va kurs",
}
MARKS = {
    MatchFlag.CHECK: "tekshirib ko'ring",
    MatchFlag.MULTIPLE: "bir nechta nomzod",
    MatchFlag.NO_NAME: "ism yo'q",
}

# ------------------------------------------------------------------------------------------ daily summary
DAILY = "Kunlik xulosa"
DAY_IS_EMPTY = "Bu kunda lid kelmagan yoki ma'lumot hali yuklanmagan."
DAY_IS_NOT_OVER = "Kun hali to'liq emas: raqamlar o'zgaradi."
PERSONS_COUNT = "{count} kishi"
DAY_BEFORE = "oldingi kun {value}"
COUNT_OF_LEADS = "{count} ta lid"
IN_30_DAYS = "oxirgi 30 kunda {value}"
NOT_KNOWN = "yana {count} tasi noma'lum"  # the answers of their time are not loaded yet
CHECK_SOME = "{count} tasini tekshirib ko'ring"
SEVERAL_FIT = "{count} tasida bir nechta nomzod"
SPENT = "sarf\u00a0{amount}"  # on one line
NO_SPEND_THAT_DAY = "sarf haqida ma'lumot yo'q"
NO_LEADS_THAT_DAY = "lidlar hali yuklanmagan"
NO_ATTENDANCE = "davomat yuklanmagan"
NO_VOUCHERS = "vaucher ro'yxati yuklanmagan"
NO_GROUP_HISTORY = "muhokama guruhi tarixi yuklanmagan"
FINISHED_GROUPS = ("guruhi tugagan,", "soati yetmaydi")
RISK_IMPOSSIBLE = "imkonsiz: {count}"
RISK_PACE = "shu sur'atda yetmaydi: {count}"
OPERATORS_OF_THE_DAY = "Operatorlarning shu kungi ishi"
HANDLED_SHORT = "Ishlov bergan"
RESPONSE_SHORT = "Javob vaqti"
OPERATORS_OF_THE_DAY_NOTES = (
    "Ishlov berilganlar ichida oldingi kunlarda kelganlari ham bor.",
    "Ikki operator ishlagan lid «Jami» qatorida bir marta sanaladi.",
    "Javob vaqti — ish vaqtida, mediana: lidlarning yarmi bundan ko'p kutmagan.",
)
NOBODY_WORKED = "Bu kunda operatorlar ishi haqida ma'lumot yo'q."
PANEL = "TTA nazorat paneli"
MADE_BY_PANEL = f"{PANEL} · {{moment}} da tuzilgan"

# ---------------------------------------------------------------------------- attendance sheet (Word, TZ 2.7)
TABEL = "Davomat tabeli"
APPROVED = "TASDIQLAYMAN"
APPROVAL_DATE = "«____» __________________ 20____-yil"
TABEL_MONTH = "{month} oyi"
TABEL_AS_OF = "{day} holatiga ko'ra"  # while the month is not over
TABEL_DISTRICTS = "Tuman (shahar): {names}"
ALL_DISTRICTS = "barchasi"
WITHOUT_DISTRICT = "tumani tanilmaganlar"
ROW_NUMBER = "T/R"
DAYS_OF_MONTH = "Oy kunlari (qatnashgan soati)"
SHEET_TOTAL = "JAMI"
SIGNATURE, SIGNER_NAME = "(imzo)", "(F.I.Sh.)"

# ----------------------------------------------------------------------------------------------- file names
FILTERED = "filtr bilan"
ENROLLED = "kursga yozilganlar"
FILE_ALL_DISTRICTS = "barcha tumanlar"
FILE_DISTRICTS = "{count} ta tuman"
