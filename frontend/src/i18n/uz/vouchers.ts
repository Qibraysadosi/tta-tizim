/** Page «Vaucher solishtirish»: every key starts with "vouchers.", texts shared with the lead card with "match.". */
export const vouchers = {
  // The answer of the owner's rules (TZ 4.6) in words. The last part of a key is a code of the API: `rule` and `why` take
  // a rule, `reason` says why nobody was found, `status` is the state of the person in the voucher system.
  "match.found": "Bor",
  "match.not_found": "Yo'q",
  "match.check": "Tekshirib ko'ring",
  "match.several": "Bir nechta nomzod",
  "match.no_name": "Ism yo'q",
  "match.rule.Q1": "Ism-familiya mos",
  "match.rule.Q2a": "Ism va telefon mos",
  "match.rule.Q2b": "Shu ismli yagona odam",
  "match.rule.Q3": "Shu kursda shu ismli odam",
  // What was compared, in two words for a column
  "match.by.Q1": "ism-familiya",
  "match.by.Q2a": "ism va telefon",
  "match.by.Q2b": "yagona ism",
  "match.by.Q3": "ism va kurs",
  "match.why.Q1": "Ismi va familiyasi vaucher tizimidagi odamniki bilan bir xil.",
  "match.why.Q1_similar": "F.I.Sh. vaucher tizimidagi odamnikiga {similarity} o'xshaydi, lekin to'liq bir xil emas.",
  "match.why.Q2a":
    "Faqat ismi ma'lum. Vaucher tizimiga {added_since}dan boshlab qo'shilganlardan birining ismi ham, telefoni ham mos.",
  "match.why.Q2a_similar":
    "Faqat ismi ma'lum. Vaucher tizimiga {added_since}dan boshlab qo'shilganlardan birining telefoni mos, ismi esa o'xshash, lekin bir xil emas.",
  "match.why.Q2b":
    "Faqat ismi ma'lum. Vaucher tizimiga {added_since}dan boshlab qo'shilganlar orasida shu ismli odam bitta.",
  "match.why.Q3": "Tanlangan kursga {voucher_since}dan boshlab vaucher olganlar orasida shu ismli odam bor.",
  "match.why.Q3_other_surname":
    "Tanlangan kursga {voucher_since}dan boshlab vaucher olganlar orasida shu ismli odam bor, lekin familiyasi boshqa.",
  "match.why.only_first_name": "Telefoni buni tasdiqlamaydi, shuning uchun bu boshqa odam bo'lishi ham mumkin.",
  "match.others": "Yana {count} kishi ham shunday mos keladi, eng yaqini tanlangan.",
  "match.reason.no_name": "Ismi yozilmagan, shuning uchun tizimdan qidirib bo'lmaydi.",
  "match.reason.several_people":
    "Faqat ismi ma'lum. Vaucher tizimida shu ismli odam bir nechta, qaysi biri ekanini aniqlab bo'lmaydi.",
  "match.reason.not_recent":
    "Faqat ismi ma'lum. Shu ismli odamlar vaucher tizimiga {added_since}dan oldin qo'shilgan.",
  "match.reason.only_phone":
    "Telefoni vaucher tizimida bor, lekin boshqa ism-familiyada. Faqat telefon mos kelsa, «bor» sanalmaydi.",
  "match.reason.not_listed": "Vaucher tizimida bunday odam topilmadi.",
  "match.status.ariza": "Ariza bergan",
  "match.status.berilgan": "Vaucher berilgan",
  "match.status.oqiyapti": "O'qiyapti",
  "match.status.tugatgan": "O'qishni tugatgan",
  "match.status.rad_etilgan": "Rad etilgan",
  "match.status.boshqa": "Boshqa holat",

  // The table
  "vouchers.subject": "Kimlarni solishtirish",
  "vouchers.subject.leads": "Lidlar",
  "vouchers.subject.sheet": "Kursga yozilganlar",
  "vouchers.answers": "Qaysilarini ko'rsatish",
  "vouchers.all": "Jami",
  "vouchers.split":
    "Bor: {sure}, bor, lekin bir nechta nomzod: {several}, bor, lekin tekshirib ko'ring: {check}, yo'q: {not_found}",
  // How far "bor" can be trusted. The last two follow the first one, each beside its colour of the bar.
  "vouchers.doubtful.check": "«Bor» deyilgan {found} tadan {count} tasini tekshirib ko'ring",
  "vouchers.doubtful.several": "«Bor» deyilgan {found} tadan {count} tasida bir nechta nomzod bor",
  "vouchers.doubtful.also_several": "yana {count} tasida bir nechta nomzod bor",
  "vouchers.how_to_check": "Qatorni bosib, ikki tomonni solishtiring: bitta odammi?",
  "vouchers.search": "Ism yoki telefon",
  "vouchers.excel": "Excel",
  "vouchers.excel_label": "Shu ro'yxatni Excelda yuklab olish",
  "vouchers.column.name": "F.I.Sh.",
  "vouchers.column.phone": "Telefon",
  "vouchers.column.course": "Kurs",
  "vouchers.column.answer": "Bor / yo'q",
  "vouchers.column.rule": "Qoida",
  "vouchers.column.mark": "Belgi",
  "vouchers.nobody_named": "«{text}» bo'yicha hech kim topilmadi",
  "vouchers.nobody_named.text": "Ismning bir qismini yoki telefonning oxirgi raqamlarini yozib ko'ring.",
  "vouchers.nobody.found": "Bu ro'yxatdan hech kim vaucher tizimida topilmadi",
  "vouchers.nobody.not_found": "Bu ro'yxatdagi hamma vaucher tizimida bor",
  "vouchers.nobody.check": "Tekshiriladigan qator yo'q",

  // One row, opened
  "vouchers.side.leads": "Lidda",
  "vouchers.side.sheet": "Jadvalda",
  "vouchers.side.citizen": "Vaucher tizimida",
  "vouchers.same": "mos",
  "vouchers.same.first_name": "ismi mos, familiyasi yozilmagan",
  "vouchers.alike": "o'xshash, bir xil emas",
  "vouchers.other": "boshqa",
  "vouchers.other.surname": "familiyasi boshqa",
  "vouchers.fact.district": "Tuman",
  "vouchers.fact.institution": "Muassasa",
  "vouchers.fact.status": "Holati",
  "vouchers.fact.added_on": "Tizimga qo'shilgan",
  "vouchers.fact.voucher_on": "Vaucher berilgan",
  "vouchers.fact.group": "Guruhi",
  "vouchers.fact.received": "Lid kelgan vaqt",
  "vouchers.fact.place": "Jadvaldagi o'rni",
  "vouchers.fact.place_value": "{row}-qator, «{sheet}» varag'i",
  "vouchers.fact.note": "Jadvaldagi izoh",
  "vouchers.open_lead": "Lid kartochkasini ochish",

  // How the rules work
  "vouchers.help": "Qoidalar qanday ishlaydi",
  "vouchers.help.short": "Qoidalar",
  "vouchers.help.intro":
    "Har bir odam vaucher tizimi ro'yxatidan uchta qoida bilan qidiriladi. Birinchi mos kelgan qoida yoziladi. Hech biri mos kelmasa, javob «yo'q».",
  "vouchers.help.found": "{count} ta",
  "vouchers.help.example": "Masalan:",
  "vouchers.help.Q1": "Ism-familiya mos",
  "vouchers.help.Q1.what":
    "Ism va familiya solishtiriladi. Lotin yoki kirill yozuvi, so'zlar tartibi, x va h, o' va o kabi farqlar hisobga olinmaydi.",
  "vouchers.help.Q1.example": "lidda «Dilnoza Karimova», tizimda «Karimova Dilnoza Anvar qizi».",
  "vouchers.help.Q1.check":
    "Bitta harfi yoki otasining ismi boshqacha bo'lsa, yonida «tekshirib ko'ring» turadi: «Karimova» va «Karimiva».",
  "vouchers.help.Q2": "Lidda faqat ism yozilgan",
  "vouchers.help.Q2.what":
    "Tizimga {added_since}dan boshlab qo'shilganlar orasidan qidiriladi. Ism bilan birga telefon ham mos kelishi yoki shu ismli odam yagona bo'lishi kerak.",
  "vouchers.help.Q2.example": "lidda «Dilnoza» va raqami, tizimda shu raqamli Karimova Dilnoza.",
  "vouchers.help.Q2.check":
    "Telefoni mos kelmagan yoki ismi ozgina boshqacha yozilgan bo'lsa, yonida «tekshirib ko'ring» turadi: bu boshqa Dilnoza bo'lishi mumkin.",
  "vouchers.help.Q3": "Shu kursda shu ismli odam",
  "vouchers.help.Q3.what":
    "Lid tanlagan kursga {voucher_since}dan boshlab vaucher olganlar orasidan shu ismli odam qidiriladi.",
  "vouchers.help.Q3.only_incomplete":
    "Lid tanlagan kursga {voucher_since}dan boshlab vaucher olganlar orasidan shu ismli odam qidiriladi. Faqat familiyasi yozilmagan lidlar uchun.",
  "vouchers.help.Q3.off": "Bu qoida sozlamada o'chirib qo'yilgan.",
  "vouchers.help.Q3.example": "lidda «Shoira», kursi massaj. Tizimda massaj kursiga vaucher olgan Shoira bor.",
  "vouchers.help.Q3.check":
    "Familiyasi boshqa yoki telefoni mos kelmagan bo'lsa, yonida «tekshirib ko'ring» turadi: bu boshqa Shoira bo'lishi mumkin.",
  "vouchers.help.Q3.check_first_name":
    "Telefoni mos kelmagan bo'lsa, yonida «tekshirib ko'ring» turadi: bu boshqa Shoira bo'lishi mumkin.",
  "vouchers.help.phone": "Faqat telefon mos kelsa",
  "vouchers.help.phone.text": "Ism-familiya boshqa bo'lsa, javob «yo'q».",
  "vouchers.help.several": "«Bir nechta nomzod» belgisi",
  "vouchers.help.several.text":
    "Qoidaga bir necha kishi mos kelgan. Ro'yxatda eng yaqini ko'rsatiladi. Ism-familiyasi bir xil odamlardan birini telefoni yoki otasining ismi ajratib bersa, bu belgi qo'yilmaydi.",
} as const;
