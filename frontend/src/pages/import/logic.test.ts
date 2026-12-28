import { describe, expect, test } from "vitest";
import type { Preview } from "./api";
import { countDropped, describeResult, readAs } from "./facts";
import {
  codeOf,
  columnProblems,
  dayColumns,
  firstStep,
  openQuestions,
  openTexts,
  previewQuery,
  restoreDraft,
  suggestedDraft,
  toAnswer,
  unusedColumns,
} from "./mapping";
import { groupProblems, type RowProblem } from "./problems";

const field = (name: string, suggested: string | null, extra: Partial<Preview["fields"][number]> = {}) => ({
  name,
  suggested,
  required: false,
  kind: "text",
  shared: false,
  ...extra,
});

const preview: Preview = {
  kind: "voucher",
  headers: [
    { key: "t r", title: "T/r", samples: ["1", "2"] },
    { key: "f i sh", title: "F.I.Sh.", samples: ["Karimova Dilnoza"] },
    { key: "holati", title: "Holati", samples: ["O'qimoqda"] },
    { key: "telefon", title: "Telefon", samples: [] },
  ],
  fields: [
    field("name", "f i sh", { required: true }),
    field("phone", "telefon", { kind: "phone" }),
    field("status", "holati", { kind: "status" }),
    field("district", null),
  ],
  value_fields: [
    {
      field: "status",
      header: "holati",
      codes: ["oqiyapti", "tugatgan"],
      values: [
        { raw: "O'qimoqda", count: 12, suggested: "oqiyapti", is_new: false },
        { raw: "Kutmoqda", count: 3, suggested: null, is_new: true },
      ],
    },
  ],
  options: { full_snapshot: true },
  saved_mapping: false,
};

describe("the answers of the wizard", () => {
  test("agreeing with everything sends the suggestions, but never that the list is complete", () => {
    const draft = suggestedDraft(preview);
    expect(openQuestions(preview, draft.options)).toEqual(["full_snapshot"]);
    expect(toAnswer(preview, { ...draft, options: { full_snapshot: true } })).toEqual({
      columns: { name: "f i sh", phone: "telefon", status: "holati" },
      values: { status: { "O'qimoqda": "oqiyapti" } },
      options: { full_snapshot: true },
    });
  });

  test("hours of a lesson have a suggestion, and only whole numbers are sent", () => {
    const attendance = { ...preview, options: { lesson_hours: 4 } };
    expect(suggestedDraft(attendance).options).toEqual({ lesson_hours: 4 });
    expect(openQuestions(attendance, { lesson_hours: 4 })).toEqual([]);
    expect([0, 2.5, NaN].map((hours) => openQuestions(attendance, { lesson_hours: hours }).length)).toEqual([1, 1, 1]);
  });

  test("a chosen meaning wins over the suggestion, and «bilmayman» leaves the text open", () => {
    const draft = {
      ...suggestedDraft(preview),
      codes: { status: { "O'qimoqda": null, Kutmoqda: "tugatgan" } },
    };
    expect(preview.value_fields.flatMap(({ field: name, values }) => values.map((value) => codeOf(draft, name, value)))).toEqual([
      null,
      "tugatgan",
    ]);
    expect(openTexts(draft, preview.value_fields)).toBe(1);
    expect(toAnswer(preview, draft).values).toEqual({ status: { Kutmoqda: "tugatgan" } });
  });

  test("texts of a status column that is left out are not sent", () => {
    const draft = suggestedDraft(preview);
    const columns = { name: "f i sh" };
    expect(toAnswer(preview, { ...draft, columns }).values).toEqual({});
  });

  test("the server is asked for the texts of a newly chosen status column", () => {
    expect(previewQuery({ name: "f i sh", status: "t r" }, ["status"])).toBe("pick=status%3At%20r");
    expect(previewQuery({ name: "f i sh" }, ["status"])).toBe("");
  });

  test("a required field without a column and a column used twice are found before the server refuses them", () => {
    expect(columnProblems(preview.fields, { phone: "telefon", district: "telefon" })).toEqual({
      name: { kind: "required" },
      district: { kind: "used_twice", field: "phone" },
    });
    const shared = [field("name", null), field("last_name", null, { shared: true })];
    expect(columnProblems(shared, { name: "f i sh", last_name: "f i sh" })).toEqual({});
  });

  test("opens at the columns, or at the only question of a file whose columns are known", () => {
    expect(firstStep(preview)).toBe("columns");
    const known = { ...preview, saved_mapping: true };
    expect(firstStep(known)).toBe("values");
    // Nothing new: the user wants to look the columns through.
    const answered = preview.value_fields.map((status) => ({
      ...status,
      values: status.values.map((value) => ({ ...value, is_new: false })),
    }));
    expect(firstStep({ ...known, value_fields: answered })).toBe("columns");
    // The required column has gone from the file.
    expect(firstStep({ ...known, fields: [field("name", null, { required: true })] })).toBe("columns");
  });

  test("names the columns that nobody reads", () => {
    expect(unusedColumns(preview, { name: "f i sh", status: "holati" }).map(({ key }) => key)).toEqual(["t r", "telefon"]);
  });

  test("the days of an attendance sheet are read, so they never stand among the columns that nobody reads", () => {
    const days = ["01.12.2026", "Se 02.12", "2026-12-03", "4", "31", "1-dekabr", "3 (Pa)"];
    const headers = ["T/r", "Guruh raqami", ...days, "Jami soat", "2026", "998001112233"].map((title) => ({ key: title, title, samples: [] }));
    const sheet = { kind: "attendance" as const, headers };
    const titles = (columns: { title: string }[]) => columns.map(({ title }) => title);
    expect(titles(dayColumns(sheet, { group: "Guruh raqami" }))).toEqual(days);
    expect(titles(unusedColumns(sheet, { group: "Guruh raqami" }))).toEqual(["T/r", "Jami soat", "2026", "998001112233"]);
    // One line for every day: then the days stand in a column, and nothing else is a day.
    expect(dayColumns(sheet, { group: "Guruh raqami", day: "4", hours: "31" })).toEqual([]);
    // In a list of people a number is only a number.
    expect(dayColumns({ ...sheet, kind: "voucher" }, {})).toEqual([]);
  });

  test("a kept draft is used as far as it still fits the file", () => {
    const kept = {
      columns: { name: "holati", phone: "eski ustun", gone: "t r" },
      codes: { status: { Kutmoqda: "tugatgan" } },
      options: { full_snapshot: false, lesson_hours: 6 },
    };
    expect(restoreDraft(preview, kept)).toEqual({
      columns: { name: "holati" },
      codes: { status: { Kutmoqda: "tugatgan" } },
      options: { full_snapshot: false },
    });
    expect(restoreDraft(preview, null)).toEqual(suggestedDraft(preview));
  });
});

describe("the result in sentences", () => {
  const texts = (kind: Parameters<typeof describeResult>[0], summary: Record<string, unknown>) =>
    describeResult(kind, summary).map(({ text }) => text);

  test("only what happened is told", () => {
    expect(
      texts("sheet", {
        sheets: ["Oktabr", "Noyabr"],
        skipped_sheets: ["Xodimlar"],
        repeated_rows: 0,
        invalid_phones: 2,
        unknown_courses: 1,
        left_out: 0,
      }),
    ).toEqual([
      "1 ta qatorning kursi lug'atda topilmadi.",
      "2 ta qatorda telefon noto'g'ri yozilgan. Odamning o'zi yuklandi.",
      "O'qilgan varaqlar: «Oktabr», «Noyabr».",
      "O'qilmagan varaqlar: «Xodimlar». Ularda kerakli ustunlar topilmadi.",
    ]);
    // A CSV file is one sheet without a name.
    expect(texts("sheet", { sheets: [""], skipped_sheets: [] })).toEqual([]);
  });

  test("each kind of file has its own words", () => {
    expect(texts("attendance", { left_out: 2, unknown_courses: 1, groups: 3 })).toEqual([
      "Faylda 3 ta guruh bor.",
      "1 ta guruhning yo'nalishi lug'atda topilmadi.",
      "2 nafar o'quvchi faylda endi yo'q va guruhidan chiqdi.",
    ]);
    expect(texts("voucher", { ours: 0, all_ours: false, unknown_statuses: 4, unknown_status_texts: ["Kutmoqda"] })).toEqual([
      "Bizning fuqarolar topilmadi: markaz nomi faylda boshqacha yozilgan bo'lishi mumkin.",
      "4 ta qatorning holatiga ma'no tanlanmagan, ular holatsiz yuklandi. Ma'nosi tanlanmagan yozuvlar: «Kutmoqda».",
    ]);
  });

  test("whoever has left is told before what is known about them, and why", () => {
    expect(texts("voucher", { taken_back: 30, left_out: 5, left_out_with_hours: 5, not_in_file: 5, is_part: false })).toEqual([
      "Shu fayl avval noto'g'ri ustun bilan yuklanganda kirgan 30 ta qator endi hisobdan chiqdi. " +
        "5 kishi bu faylda yo'q, ular endi hisobga olinmaydi. " +
        "Ulardan 5 nafarining davomati bor edi. Ismi yoki ariza sanasi tuzatilgan bo'lsa, davomat faylini qayta yuklang.",
      "Fayl to'liq ro'yxat deb o'qildi.",
    ]);
    expect(texts("sheet", { brought_back: 4, is_part: true })).toEqual([
      "4 kishi hisobga qaytdi: shu fayl avval to'liq ro'yxat deb o'qilganda ular chiqib ketgan edi.",
      "Fayl ro'yxatning bir qismi deb o'qildi.",
    ]);
    expect(texts("ads", { taken_back: 2 })).toEqual([
      "Shu fayl avval noto'g'ri ustun bilan yuklanganda kirgan 2 ta qator o'chirildi.",
    ]);
  });

  test("the last day of the data is told, and a student who may stand there twice", () => {
    const facts = describeResult("attendance", { maybe_doubled: 3, last_day: "2026-12-19", is_part: true });
    expect(facts.map(({ text }) => text)).toEqual([
      expect.stringMatching(/^3 nafar yangi o'quvchining ismi vaucher ro'yxatida ham bor\./),
      "Oxirgi dars: 19-dekabr.",
      "Faylda davomatning bir qismi bor deb o'qildi.",
    ]);
    expect(facts[0]?.isWarning).toBe(true);
    expect(texts("voucher", { last_day: "2026-12-19" })).toEqual(["Oxirgi ariza: 19-dekabr."]);
  });

  test("how the list was read, and whether anybody has come or gone with it", () => {
    expect(readAs({ is_part: true, left_out: 0, not_in_file: 7 })).toEqual({ isPart: true, gone: 0, missing: 7 });
    // An import from before the question was noted.
    expect(readAs({ left_out: 3 })).toBeNull();
    expect(countDropped({ left_out: 1, taken_back: 2, brought_back: 3, days_removed: 4, not_in_file: 100 })).toBe(10);
  });

  test("a Telegram export tells about leads, reactions and messages that are no leads", () => {
    const facts = describeResult("telegram", {
      leads: { new: 12, unchanged: 40 },
      reactions: { added: 5 },
      cards: { ok: 10, partial: 1, unrecognized: 1 },
      unknown_emoji: { "🔥": 3, custom: 1 },
      skipped: { service: 2, chat: 7 },
      chats: [
        { name: "Lidlar", messages: 60, is_older: false },
        { name: "Muhokama", messages: 90, is_older: true },
      ],
    });
    expect(facts.map(({ text }) => text)).toEqual([
      "Lidlar: 12 ta yangi.",
      "Reaksiyalar: 5 ta qo'shilgan.",
      "1 ta kartochkani panel o'qiy olmadi. 1 ta kartochkaning faqat bir qismi o'qildi.",
      "Ma'nosi belgilanmagan reaksiyalar: 🔥 ×3, premium emoji ×1.",
      "«Muhokama»: bundan yangiroq eksport avval yuklangan, shuning uchun faqat yetishmagan lid va izohlar qo'shildi.",
      "Olinmagan xabarlar: xizmat xabari 2 ta, oddiy suhbat 7 ta.",
      "O'qilgan chatlar: «Lidlar» (60 ta xabar), «Muhokama» (90 ta xabar).",
    ]);
    expect(
      texts("telegram", { missing: { course: 60, district: 2 }, unknown_labels: { Qiziqishi: 57 }, other_people: 3 }),
    ).toEqual([
      "60 ta yangi kartochkada kurs topilmadi. 2 ta yangi kartochkada tuman topilmadi. Shu kartochkalarda panel bilmaydigan so'zlar bor: «Qiziqishi» ×57. Kurs yoki tuman shulardan birining yonida yozilgan bo'lsa, so'zni sozlamaga qo'shing, lidlar o'zi qayta o'qiladi.",
      "3 kishi lid bo'lmadi: ular boshqa odam bilan bitta xabarga yozilgan. Panel har xabardan bittadan odam oladi.",
    ]);
    expect(texts("telegram", { missing: { course: 1 }, unknown_labels: {}, other_people: 0 })).toEqual([
      "1 ta yangi kartochkada kurs topilmadi.",
    ]);
    expect(texts("telegram", { chats: [{ name: "Lidlar", messages: 60, is_older: true }] })).toEqual([
      "Bundan yangiroq eksport avval yuklangan, shuning uchun faqat yetishmagan lid va izohlar qo'shildi.",
      "O'qilgan chatlar: «Lidlar» (60 ta xabar).",
    ]);
    expect(facts.find(({ key }) => key === "unknown_emoji")?.fix?.to).toBe("/sozlamalar/reaksiyalar");
  });

  test("a report of adverts tells the sum to compare with, and which campaigns have no course", () => {
    const campaigns = Array.from({ length: 7 }, (_, index) => `Umumiy ${index + 1}`);
    expect(
      texts("ads", {
        first_day: "2025-12-01",
        last_day: "2025-12-21",
        spend: { USD: "1152.3", "": "10.00" },
        sum_rows: 1,
        merged_rows: 0,
        replaced_rows: 12,
        campaigns_without_course: campaigns,
      }).map((text) => text.replaceAll("\u00a0", " ")),
    ).toEqual([
      "Jami sarf: 1 152,30 $, 10 (valyutasi yozilmagan). Uni kabinetdagi «Amount spent» yig'indisi bilan solishtirib ko'ring.",
      "Davr: 01.12.2025 – 21.12.2025.",
      "Nomidan kursi aniqlanmagan kampaniyalar: «Umumiy 1», «Umumiy 2», «Umumiy 3», «Umumiy 4», «Umumiy 5», yana 2 ta. Ularning sarfi umumiy sanaladi.",
      "Shu kunlarning bazadagi 12 ta eski qatori yangisiga almashtirildi: avval hisobot boshqacha bo'linib yoki boshqa nom bilan yuklangan edi.",
      "1 ta yakun qatori olinmadi, aks holda sarf ikki marta sanalardi.",
    ]);
  });

  test("a summary from a newer server does not break the page", () => {
    const strange = { spend: "12", first_day: "1-dekabr", last_day: 5, sheets: 7, campaigns_without_course: { a: 1 }, reach: 3 };
    expect(texts("ads", strange)).toEqual([]);
  });
});

describe("rows with a problem", () => {
  const problem = (row: number | null, code: string, extra: Partial<RowProblem> = {}): RowProblem => ({
    row,
    code,
    column: null,
    params: { sheet: "Oktabr" },
    ...extra,
  });

  test("are put together by reason; neighbours become a range", () => {
    const groups = groupProblems(
      [
        problem(5, "phone_invalid"),
        problem(14, "no_name_and_phone"),
        problem(6, "phone_invalid"),
        problem(7, "phone_invalid"),
        problem(1290, "phone_invalid"),
        problem(8, "phone_invalid", { params: { sheet: "Noyabr" } }),
      ],
      "sheet",
    );
    expect(groups.map(({ text, place, isRefused, rows }) => ({ text, place, isRefused, rows }))).toEqual([
      {
        text: "Telefonda raqam yetishmaydi yoki ortiqcha",
        place: "«Oktabr» varag'ida",
        isRefused: false,
        rows: ["5–7", "1\u00a0290"],
      },
      { text: "Ism ham, telefon ham yozilmagan", place: "«Oktabr» varag'ida", isRefused: true, rows: ["14"] },
      { text: "Telefonda raqam yetishmaydi yoki ortiqcha", place: "«Noyabr» varag'ida", isRefused: false, rows: ["8"] },
    ]);
  });

  test("name the column and the day when a row has several", () => {
    const [hours, day] = groupProblems(
      [
        problem(9, "hours_invalid", { column: "hours", params: { sheet: "", day: "01.12.2026" } }),
        problem(3, "day_in_future", { column: "day", params: { sheet: "", day: "31.12.2026" } }),
      ],
      "attendance",
    );
    expect(hours?.text).toBe("Soat o'rnida o'qib bo'lmaydigan yozuv yoki 12 dan katta son");
    expect(hours?.rows).toEqual(["9 (01.12.2026)"]);
    expect(hours?.place).toBeNull();
    expect(day?.rows).toEqual(["3 (31.12.2026)"]);
  });

  test("a list has several dates, so the wrong one is named", () => {
    const [group] = groupProblems([problem(3, "date_invalid", { column: "voucher_on" })], "voucher");
    expect(group).toMatchObject({ text: "Sanani o'qib bo'lmadi: vaucher berilgan sana", isRefused: false, rows: ["3"] });
  });

  test("messages of a chat and unknown codes", () => {
    const groups = groupProblems(
      [
        problem(120, "telegram_bad_message", { column: "date", params: { chat: "TA lidlar" } }),
        problem(4, "brand_new_code"),
      ],
      "telegram",
    );
    expect(groups.map(({ text, place }) => [text, place])).toEqual([
      ["Xabar buzilgan", "«TA lidlar» chatida"],
      ["Boshqa muammo (brand_new_code)", "«Oktabr» varag'ida"],
    ]);
  });
});
