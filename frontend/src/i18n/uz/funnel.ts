/** Page «Voronka»: every key starts with "funnel.". */
export const funnel = {
  "funnel.stages": "Voronka bosqichlari",
  "funnel.stage.lead": "Lid",
  "funnel.stage.processed": "Ishlov berildi",
  "funnel.stage.keladi": "Keladi",
  "funnel.stage.voucher": "Vaucher tizimida bor",
  "funnel.stage.studying": "O'qiyapti yoki tugatgan",
  "funnel.stage.finished": "Tugatgan",

  // The step where most leads stopped, as the title of the chart
  "funnel.loss.processed": "{from} ta liddan {lost} tasiga hali ishlov berilmagan",
  "funnel.loss.keladi": "«Ishlov berildi» bosqichiga yetgan {from} ta liddan {lost} tasi «keladi» bosqichiga yetmagan",
  "funnel.loss.voucher": "«Keladi» bosqichiga yetgan {from} ta liddan {lost} tasi vaucher tizimida yo'q",
  "funnel.loss.studying": "Vaucher tizimidagi {from} ta liddan {lost} tasi hali o'qishni boshlamagan",
  "funnel.loss.note": "Eng ko'p lid shu joyda to'xtab qolgan.",

  "funnel.processed_mark": "Reaksiya yoki izohi bor: {count}",
  "funnel.keladi_mark": "«Keladi» belgisi bor: {count}",
  "funnel.to_check": "Shundan {count} tasini tekshirib ko'ring",
  "funnel.still_studying": "{count} tasi hozir o'qiyapti",
  "funnel.explanation":
    "Vaucher tizimida topilgan lid oldingi bosqichlardan ham o'tgan sanaladi, belgisi qo'yilmagan bo'lsa ham.",
  "funnel.no_vouchers": "Vaucher ro'yxati yuklanmagan, shuning uchun keyingi bosqichlar noma'lum.",
  "funnel.no_work":
    "Muhokama guruhi tarixi yuklanmagan, shuning uchun «Ishlov berildi» va «Keladi» bosqichlari noma'lum.",

  // Comparison
  "funnel.compare": "Taqqoslash",
  "funnel.compare.by": "Nimani taqqoslash",
  "funnel.compare.note.course": "Ishlov berilgan, «keladi» degan va keyingi bosqichlarga yetgan lidlar foizi. «O'qiyapti» tugatganlar bilan birga sanalgan. Qatorni bossangiz, kurs voronkasi ochiladi.",
  "funnel.compare.note.district": "Ishlov berilgan, «keladi» degan va keyingi bosqichlarga yetgan lidlar foizi. «O'qiyapti» tugatganlar bilan birga sanalgan. Qatorni bossangiz, tuman voronkasi ochiladi.",
  "funnel.compare.note.source": "Ishlov berilgan, «keladi» degan va keyingi bosqichlarga yetgan lidlar foizi. «O'qiyapti» tugatganlar bilan birga sanalgan. Qatorni bossangiz, manba voronkasi ochiladi.",
  "funnel.compare.rest.course": "Yana {count} ta kurs",
  "funnel.compare.rest.district": "Yana {count} ta tuman",
  "funnel.compare.rest.source": "Yana {count} ta manba",
  "funnel.column.lead": "Lid",
  "funnel.column.processed": "Ishlov",
  "funnel.column.keladi": "Keladi",
  "funnel.column.voucher": "Vaucher",
  "funnel.column.studying": "O'qiyapti",
  "funnel.column.finished": "Tugatgan",
} as const;
