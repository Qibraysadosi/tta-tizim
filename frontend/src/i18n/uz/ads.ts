/** Page «Reklama»: every key starts with "ads.". */
export const ads = {
  "ads.covered": "Faqat {days} bo'yicha: qolgan kunlar reklama faylida yo'q yoki lidlari yuklanmagan.",
  // A file that was never uploaded looks the same as days without a row because adverts were paused
  "ads.gaps":
    "{days} reklama fayllarida yo'q, shu kunlarning lidlari ham hisobga olinmadi. Reklama to'xtatilgan bo'lsa, oldingi va keyingi kunlarni ham olgan bitta hisobot yuklang.",

  // What one person cost, and by how many people the money was divided
  "ads.per_keladi": "Bitta «keladi» narxi",
  "ads.per_lead": "Bitta lid narxi",
  "ads.per_voucher": "Bitta vaucher narxi",
  "ads.keladi": "{count} ta lid «keladi» holatida",
  "ads.no_keladi": "hali hech kim «keladi» holatida emas",
  "ads.work_not_loaded": "muhokama guruhi yuklanmagan",
  "ads.leads": "{count} ta lid",
  "ads.no_leads": "bu kunlarda lid kelmagan",
  "ads.to_check": "{count} tasi tekshirilsin",
  "ads.several": "{count} tasida bir nechta nomzod",
  "ads.no_voucher": "vaucher tizimida hech kim topilmadi",
  "ads.voucher_not_loaded": "vaucher ro'yxati yuklanmagan",

  // The money itself
  "ads.spend": "Sarf",
  "ads.spend_by_day": "Kunlik reklama sarfi",
  "ads.before": "oldingi davrda {sum}",

  // Campaigns
  "ads.campaigns": "Kampaniyalar",
  "ads.campaigns_note": "Kabinet lidlari — Meta reklama kabineti sanagani, kanaldagi lidlar soni boshqacha bo'lishi mumkin",
  "ads.campaign": "Kampaniya",
  "ads.impressions": "Ko'rsatishlar",
  "ads.clicks": "Bosishlar",
  "ads.click_rate": "Bosish ulushi",
  "ads.reported_leads": "Kabinet lidlari",
  "ads.per_reported_lead": "Kabinet lidi narxi",

  // Why there is nothing to show
  "ads.none.period.title": "Bu davr uchun reklama sarfi yo'q",
  "ads.none.period.text":
    "{days}: shu vaqtda reklama bo'lmagan yoki uning fayli hali yuklanmagan. Boshqa davrni tanlab ko'ring.",
  "ads.none.leads.title": "Bu kunlarning lidlari hali yuklanmagan",
  "ads.none.leads.text":
    "{days}: reklama sarfi bor, lekin uni nechta lidga bo'lishni bilib bo'lmaydi. Telegram kanalini eksport qilib, yuklang.",
  "ads.none.course.title": "Bu kurs uchun reklama sarfi topilmadi",
  "ads.none.course.text":
    "Pul qaysi kursga ketgani kampaniya nomidan bilinadi. Shu davrda nomida bu kurs yozilgan kampaniya yo'q.",
  "ads.none.unknown_course.title": "Kursi tanilmagan lidlar narxini hisoblab bo'lmaydi",
  "ads.none.unknown_course.text":
    "Pul qaysi kursga ketgani kampaniya nomidan bilinadi, kursi tanilmagan lidlarga esa uni bo'lib bo'lmaydi.",
  "ads.none.source.title": "Bu manba uchun narx hisoblanmaydi",
  "ads.none.source.text": "Reklama orqali lidlar faqat Meta formadan keladi, shuning uchun pulni boshqa manbalarga bo'lib bo'lmaydi.",
  "ads.any_course": "Kurs filtrini olib tashlash",
  "ads.any_source": "Manba filtrini olib tashlash",
} as const;
