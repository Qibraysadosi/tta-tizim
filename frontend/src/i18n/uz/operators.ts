/** Page «Operatorlar» and the page of one operator: every key starts with "operators.". */
export const operators = {
  // Quick choice of the period
  "operators.length": "Davr",
  "operators.length.today": "Kun",
  "operators.length.7d": "Hafta",
  "operators.length.30d": "Oy",

  // The number stands before these words
  "operators.handled_leads": "ta lidga ishlov berildi",
  // Every other page counts by the day the lead arrived
  "operators.by_work_day": "Ish qilingan kun bo'yicha: lidning o'zi oldinroq kelgan bo'lishi mumkin.",
  "operators.total_note": "{comments} ta izoh, o'rtacha javob vaqti {time} (ish vaqti hisobida)",
  "operators.comments_written": "{count} ta izoh yozilgan",
  "operators.chart": "Kunlik ish",
  "operators.chart_none": "«Holatsiz»: shu kuni faqat izoh yozilgan, natijasi boshqa kuni belgilangan bo'lishi mumkin.",

  // One under another
  "operators.list": "Kim qancha ishladi",
  "operators.list_note": "O'rtacha javob faqat ish soatlari bo'yicha: tun va dam olish kunlari sanalmaydi.",
  "operators.name": "Operator",
  "operators.handled": "Ishlov berdi",
  "operators.result": "Natijasi",
  "operators.keladi": "Keladi",
  "operators.comments": "Izohlar",
  "operators.answer": "O'rtacha javob",

  // One operator
  "operators.missing": "Bunday operator topilmadi",
  "operators.missing.text": "Havola eskirgan yoki bu operator hisobotda sanalmaydi.",
  "operators.to_list": "Hamma operatorlar",
  "operators.leads": "Ishlov berilgan lidlar",
  "operators.all_leads": "Hammasi, {count} ta lid",
  "operators.speed": "Javob tezligi",
  "operators.speed_of_operator": "Birinchi bo'lib shu operator javob bergan {count} ta lid bo'yicha.",
  "operators.speed_of_everybody": "Shu davrda birinchi marta javob berilgan {count} ta lid bo'yicha.",
  "operators.speed.working": "Ish vaqtida",
  "operators.speed.calendar": "Mijoz kutgani",
  "operators.speed.average": "O'rtacha",
  "operators.speed.median": "Yarmi shundan tez",
  "operators.speed.p90": "10 tadan 9 tasi shundan tez",
} as const;
