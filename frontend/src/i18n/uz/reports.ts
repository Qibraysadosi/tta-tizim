/** Page «Hisobotlar»: every key starts with "reports.". */
export const reports = {
  // The button beside a list, on every page that can save its list as a table
  "reports.excel": "Excel",
  "reports.excel_label": "Shu ro'yxatni Excel'da yuklab olish",
  // After a tap on a download button, on every page that makes a document
  "reports.saved": "Yuklab olindi: {name}",
  "reports.not_downloaded": "Fayl tayyor, lekin yuklab olinmadi. Uni «Hisobotlar» sahifasidan oling.",

  // The last part of a key is a code of the API. The names are those of the files themselves
  "reports.kind.daily_pdf": "Kunlik xulosa",
  "reports.kind.weekly_xlsx": "Haftalik hisobot",
  "reports.kind.monthly_xlsx": "Oylik hisobot",
  "reports.kind.leads_xlsx": "Lidlar",
  "reports.kind.matching_xlsx": "Vaucher solishtirish",
  "reports.kind.tabel_docx": "Davomat tabeli",

  // Making a new one
  "reports.about.daily_pdf": "Kunning asosiy raqamlari bir betda",
  "reports.about.weekly_xlsx": "Operatorlar, kurslar, tumanlar, voronka, vaucher",
  "reports.about.monthly_xlsx": "Xuddi shu jadvallar butun oy uchun",
  "reports.choose.daily_pdf": "Kun",
  "reports.choose.weekly_xlsx": "Hafta",
  "reports.choose.monthly_xlsx": "Oy",
  "reports.get.daily_pdf": "PDF yuklab olish",
  "reports.get.weekly_xlsx": "Excel yuklab olish",
  "reports.get.monthly_xlsx": "Excel yuklab olish",

  // Those made before
  "reports.history": "Oldingi hisobotlar",
  "reports.history_empty": "Hali birorta hisobot tuzilmagan.",
  "reports.name": "Hisobot",
  "reports.author": "Kim tuzgan",
  "reports.created": "Qachon",
  "reports.size": "Hajmi",
  "reports.actions": "Amallar",
  "reports.enrolled": "Kursga yozilganlar jadvali",
  "reports.filtered": "filtr bilan",
  "reports.all_districts": "barcha tumanlar",
  "reports.districts": "{count} ta tuman",
  "reports.unknown_district": "tumani tanilmaganlar",
  "reports.download": "Yuklab olish: {name}",
  "reports.delete": "O'chirish: {name}",
  "reports.delete_title": "Hisobot o'chirilsinmi?",
  "reports.delete_text":
    "«{name}» fayli serverdan butunlay o'chadi. Kerak bo'lib qolsa, hisobotni qaytadan tuzish mumkin.",
  "reports.deleted": "Hisobot o'chirildi.",
} as const;
