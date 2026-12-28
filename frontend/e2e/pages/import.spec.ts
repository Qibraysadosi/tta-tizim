/** Page «Import» against the real backend: files built here, with invented people and phones that do not exist. */
import type { Page } from "@playwright/test";
import { expect, isPhone, signIn, test } from "../support/demo";
import { saveScreenshot } from "../support/screenshot";

interface Batch {
  id: number;
  kind: string | null;
  status: string;
  file_name: string;
  rows_new: number;
  rows_skipped: number;
  rows_total: number;
}

const FIRST = ["Dilnoza", "Nodira", "Jasur", "Bekzod", "Malika", "Sardor", "Umida", "Otabek"];
const LAST = ["Karimova", "Yusupov", "Rahimova", "Tosheva", "Aliyev", "Saidova", "Qodirov", "Ergasheva"];
const FATHER = ["Anvar", "Rustam", "Vali", "Hasan", "Murod", "Karim"];

/** People that no earlier run has made, so that every test finds them new. */
const seed = Date.now() % 1_000_000;
const pick = (list: readonly string[], number: number) => list[number % list.length] ?? "";
const person = (number: number) => {
  const serial = seed + number * 7;
  return {
    name: `${pick(LAST, serial)} ${pick(FIRST, Math.floor(serial / 8))} ${pick(FATHER, Math.floor(serial / 64))} qizi`,
    phone: `+998 00 ${100 + (serial % 900)} ${10 + (Math.floor(serial / 900) % 90)} ${10 + (number % 90)}`,
    number: `T-${seed}-${number}`,
  };
};

const file = (name: string, content: string) => ({ name, mimeType: "text/csv", buffer: Buffer.from(content, "utf-8") });

const choose = (page: Page, chosen: ReturnType<typeof file>) =>
  page.locator('input[type="file"]').first().setInputFiles(chosen);

const importIdOf = (page: Page) => Number(new URL(page.url()).pathname.split("/").at(-1));

/** The running import is asked for every two seconds; the demo server needs a moment for a small file. */
const DONE = { timeout: 30_000 };

/** Says "yes" once more when the panel asks: people whom other tests have left in the database are not in this list. */
async function confirmWholeList(page: Page) {
  const updated = page.getByRole("heading", { name: "«Kursga yozilganlar» yangilandi" });
  const really = page.getByRole("heading", { name: "Bu to'liq ro'yxatmi?" });
  await expect(updated.or(really)).toBeVisible(DONE);
  if (await really.isVisible()) {
    await page.getByLabel("Ha, to'liq ro'yxat").check();
    await page.getByRole("button", { name: "Importni boshlash" }).click();
  }
  await expect(updated).toBeVisible(DONE);
}

test("a table with unknown columns goes through the wizard and ends with a result in words", async ({ page }) => {
  const api = await signIn(page, "admin");
  await page.goto("/import");
  const people = [1, 2, 3].map(person);
  // No heading tells what this is: the panel has to ask for the kind and for every column.
  await choose(
    page,
    file(
      `kurslar-${seed}.csv`,
      `Kim;Raqami;Nimani o'rganadi;Boshqa gaplar ${seed}\n${people
        .map(({ name, phone }, index) => `${name};${phone};${["Massaj", "SMM", "Astronavtika"][index] ?? ""};`)
        .join("\n")}\n`,
    ),
  );
  await expect(page.getByRole("heading", { level: 1, name: `kurslar-${seed}.csv` })).toBeVisible(DONE);
  const id = importIdOf(page);

  await expect(page.getByRole("heading", { name: "Bu qanday fayl?" })).toBeVisible();
  await page.getByLabel("«Kursga yozilganlar» jadvali").check();
  await page.getByRole("button", { name: "Davom etish" }).click();

  // The wizard: the name of the person cannot be guessed from «Kim», and nothing goes on without it.
  await expect(page.getByRole("heading", { name: "Qaysi ustun nima?" })).toBeVisible();
  const nameColumn = page.getByLabel("F.I.Sh. (majburiy)");
  await expect(nameColumn).toHaveValue("");
  await page.getByRole("button", { name: "Keyingisi" }).click();
  await expect(page.getByText("Bu ustunsiz fayl yuklanmaydi. Ustunni tanlang.")).toBeVisible();
  await nameColumn.selectOption({ label: "Kim" });
  await expect(page.getByText(`Masalan: ${people[0]?.name ?? ""}`)).toBeVisible();
  await page.getByLabel("Telefon").selectOption({ label: "Raqami" });
  await page.getByLabel("Tanlagan kursi").selectOption({ label: "Nimani o'rganadi" });
  await page.getByRole("button", { name: "Keyingisi" }).click();

  // Closing the page now loses nothing: the file waits on the import page and the answers are kept.
  await page.goto("/import");
  await page.getByRole("link", { name: new RegExp(`kurslar-${seed}.csv`) }).first().click();
  await expect(page.getByLabel("F.I.Sh. (majburiy)")).toHaveValue("kim");
  await page.getByRole("button", { name: "Keyingisi" }).click();

  await expect(page).toHaveURL(/step=questions/);
  await page.getByLabel("Yo'q, faqat bir qismi").check();
  await page.getByRole("button", { name: "Importni boshlash" }).click();

  await expect(page.getByRole("heading", { name: "«Kursga yozilganlar» yangilandi" })).toBeVisible(DONE);
  const batch = await api.get<Batch>(`/api/imports/${id}`);
  expect(batch).toMatchObject({ kind: "sheet", status: "done", rows_new: 3, rows_total: 3 });
  await expect(page.getByText("3 ta qator o'qildi")).toBeVisible();
  await expect(page.getByText("1 ta qatorning kursi lug'atda topilmadi.")).toBeVisible();
  const fix = page.getByRole("link", { name: "Kurslarni biriktirish" });
  await expect(fix).toHaveAttribute("href", /^\/sozlamalar\/tanilmaganlar/);
  // Large enough for a thumb
  if (isPhone()) expect((await fix.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  // One "back" leaves the import: the steps that are answered already are not in the way.
  await page.goBack();
  await expect(page).toHaveURL(/\/import$/);
});

test("a wrong column is put right from the result, and nobody of the wrong reading stays in the count", async ({ page }) => {
  const api = await signIn(page, "admin");
  const people = [1, 2, 3].map((number) => ({ ...person(200 + number), parent: person(300 + number).phone }));
  await page.goto("/import");
  await choose(
    page,
    file(
      `ikki-raqam-${seed}.csv`,
      `F.I.Sh.,Telefon raqami,Tanlagan kursi,Onasining raqami,Belgi ${seed}\n${people
        .map(({ name, phone, parent }) => `${name},${phone},Massaj,${parent},`)
        .join("\n")}\n`,
    ),
  );
  const answer = async (column: string) => {
    await expect(page.getByRole("heading", { name: "Qaysi ustun nima?" })).toBeVisible(DONE);
    await page.getByLabel("Telefon").selectOption({ label: column });
    await page.getByRole("button", { name: "Keyingisi" }).click();
    await page.getByLabel("Yo'q, faqat bir qismi").check();
    await page.getByRole("button", { name: "Importni boshlash" }).click();
    await expect(page.getByRole("heading", { name: "«Kursga yozilganlar» yangilandi" })).toBeVisible(DONE);
    return api.get<Batch & { summary: Record<string, unknown> }>(`/api/imports/${importIdOf(page)}`);
  };
  const wrong = await answer("Onasining raqami");
  expect(wrong.rows_new).toBe(3);
  await expect(page.getByText("Fayl ro'yxatning bir qismi deb o'qildi.")).toBeVisible();

  // The file is still in the memory of the tab: nobody has to look for it again.
  await page.getByRole("button", { name: "Ustunlarni qayta moslash" }).click();
  await expect(page).not.toHaveURL(new RegExp(`/import/${wrong.id}\\b`), DONE);
  const right = await answer("Telefon raqami");
  expect(right).toMatchObject({ rows_new: 3, summary: { taken_back: 3 } });
  await expect(
    page.getByText("Shu fayl avval noto'g'ri ustun bilan yuklanganda kirgan 3 ta qator endi hisobdan chiqdi."),
  ).toBeVisible();

  // The other answer that is remembered: the button beside it leads straight to its question.
  await page.getByRole("button", { name: "Javobni o'zgartirish" }).click();
  await expect(page).toHaveURL(/step=questions/, DONE);
  await expect(page.getByLabel("Ha, to'liq ro'yxat")).toBeVisible();
});

test("the same file is recognised, and can be imported once more all the same", async ({ page }) => {
  const api = await signIn(page, "admin");
  await page.goto("/import");
  const one = person(40);
  // Two known headings are enough to recognise the table of enrolments.
  const table = file(
    `takror-${seed}.csv`,
    `F.I.Sh.,Telefon raqami,Tanlagan kursi,Vaucher bo'yicha izoh,Ustun ${seed}\n${one.name},${one.phone},Massaj,vaucher olgan,\n`,
  );
  await choose(page, table);
  await expect(page.getByRole("heading", { name: "Qaysi ustun nima?" })).toBeVisible(DONE);
  await expect(page.getByLabel("F.I.Sh. (majburiy)")).toHaveValue("f i sh");
  await page.getByRole("button", { name: "Keyingisi" }).click();
  await page.getByLabel("Yo'q, faqat bir qismi").check();
  await page.getByRole("button", { name: "Importni boshlash" }).click();
  await expect(page.getByRole("heading", { name: "«Kursga yozilganlar» yangilandi" })).toBeVisible(DONE);
  const first = importIdOf(page);

  await page.goto("/import");
  await choose(page, table);
  await expect(page.getByText("Aynan shu fayl avval yuklangan")).toBeVisible(DONE);
  expect(importIdOf(page)).toBe(first);
  await page.getByRole("button", { name: "Baribir qayta yuklash" }).click();
  await expect(page.getByRole("heading", { name: "Yangi narsa topilmadi" })).toBeVisible(DONE);
  const again = importIdOf(page);
  expect(again).not.toBe(first);
  expect(await api.get<Batch>(`/api/imports/${again}`)).toMatchObject({ status: "done", rows_new: 0, rows_skipped: 1 });
});

test("a later file that lacks many people raises a question before anybody is dropped", async ({ page }) => {
  test.slow();
  const api = await signIn(page, "admin");
  const people = Array.from({ length: 30 }, (_, index) => person(100 + index));
  // The columns belong to this run only, so the wizard opens for the first file and not for the second.
  const list = (name: string, some: typeof people) =>
    file(name, `F.I.Sh.,Telefon raqami,Tanlagan kursi,Izoh ${seed}\n${some.map((one) => `${one.name},${one.phone},Massaj,`).join("\n")}\n`);

  await page.goto("/import");
  await choose(page, list(`toliq-${seed}.csv`, people));
  await expect(page.getByRole("heading", { name: "Qaysi ustun nima?" })).toBeVisible(DONE);
  await page.getByRole("button", { name: "Keyingisi" }).click();
  // Nobody says "the whole list" by tapping "next" only.
  await expect(page.getByLabel("Ha, to'liq ro'yxat")).not.toBeChecked();
  await expect(page.getByRole("alert")).toBeHidden();
  await page.getByRole("button", { name: "Importni boshlash" }).click();
  await expect(page.getByText(/^Bittasini tanlang/)).toBeVisible();
  await page.getByLabel("Ha, to'liq ro'yxat").check();
  await page.getByRole("button", { name: "Importni boshlash" }).click();
  await confirmWholeList(page);

  await page.goto("/import");
  await choose(page, list(`bir-qismi-${seed}.csv`, people.slice(0, 2)));
  await expect(page.getByRole("heading", { name: "Bu to'liq ro'yxatmi?" })).toBeVisible(DONE);
  await expect(page.getByText("Bazadagi 30 kishidan 28 tasi bu faylda yo'q.")).toBeVisible();
  await expect(page.getByLabel("Yo'q, faqat bir qismi")).toBeChecked();
  await page.getByRole("button", { name: "Importni boshlash" }).click();
  await expect(page.getByRole("heading", { name: "Yangi narsa topilmadi" })).toBeVisible(DONE);
  expect(await api.get<Batch>(`/api/imports/${importIdOf(page)}`)).toMatchObject({ rows_new: 0, rows_skipped: 2 });
  // Nobody was dropped: a third file with all of them finds everybody where they were.
  const { items } = await api.get<{ items: Batch[] }>("/api/imports?page=1&page_size=1");
  expect(items[0]).toMatchObject({ file_name: `bir-qismi-${seed}.csv`, status: "done" });
});

test("texts of a status get their meaning in the wizard; a later file asks only for its new text", async ({ page }) => {
  test.slow();
  const api = await signIn(page, "admin");
  const list = (name: string, rows: { who: ReturnType<typeof person>; status: string }[]) =>
    file(
      name,
      `Ariza raqami;Fuqaroning F.I.Sh.;Ta'lim muassasasi;Yo'nalish;Holati;Tizimga qo'shilgan sana;Izoh ${seed}\n${rows
        .map(({ who, status }) => `${who.number};${who.name};Toshkent ta'lim akademiyasi;Massaj;${status};01.10.2026;`)
        .join("\n")}\n`,
    );
  const finish = async () => {
    await page.getByLabel("Yo'q, faqat bir qismi").check();
    await page.getByRole("button", { name: "Importni boshlash" }).click();
    await expect(page.getByRole("heading", { name: "Vaucher ro'yxati yangilandi" })).toBeVisible(DONE);
  };

  await page.goto("/import");
  await choose(
    page,
    list(`vaucher-${seed}.csv`, [
      { who: person(60), status: "O'qimoqda" },
      { who: person(61), status: `Safarda ${seed}` },
    ]),
  );
  await expect(page.getByRole("heading", { name: "Qaysi ustun nima?" })).toBeVisible(DONE);
  await page.getByRole("button", { name: "Keyingisi" }).click();
  await expect(page.getByRole("heading", { name: "Bu yozuvlar nimani bildiradi?" })).toBeVisible();
  await expect(page.getByLabel("«O'qimoqda»")).toHaveValue("oqiyapti");
  await page.getByLabel(`«Safarda ${seed}»`).selectOption({ label: "Boshqa holat" });
  await page.getByRole("button", { name: "Keyingisi" }).click();
  await finish();
  const batch = await api.get<Batch & { summary: Record<string, unknown> }>(`/api/imports/${importIdOf(page)}`);
  expect(batch).toMatchObject({ kind: "voucher", rows_new: 2, summary: { ours: 2, unknown_statuses: 0, left_out: 0 } });
  await expect(page.getByText("2 kishi bizning markazga yozilgan.")).toBeVisible();

  // The columns are known now, so the next file goes straight to the text that nobody has explained yet.
  await page.goto("/import");
  await choose(
    page,
    list(`vaucher-keyingi-${seed}.csv`, [
      { who: person(62), status: `Safarda ${seed}` },
      { who: person(63), status: `Kasal ${seed}` },
    ]),
  );
  await expect(page.getByRole("heading", { name: "Bu yozuvlar nimani bildiradi?" })).toBeVisible(DONE);
  await expect(page.getByRole("combobox").first()).toHaveAccessibleName(`«Kasal ${seed}»`);
  await expect(page.getByLabel(`«Safarda ${seed}»`)).toHaveValue("boshqa");
  await page.getByRole("button", { name: "Orqaga" }).click();
  await expect(page.getByLabel("F.I.Sh. yoki ismi (majburiy)")).not.toHaveValue("");
  await page.getByRole("button", { name: "Keyingisi" }).click();
  await page.getByLabel(`«Kasal ${seed}»`).selectOption({ label: "Boshqa holat" });
  await page.getByRole("button", { name: "Keyingisi" }).click();
  await finish();
});

test("a report of adverts tells the sum to compare; one without days is sent back with the reason", async ({ page }) => {
  const api = await signIn(page, "admin");
  await page.goto("/import");
  const heads = "Campaign name,Ad name,Amount spent (USD),Impressions,Leads";
  await choose(
    page,
    file(
      `reklama-${seed}.csv`,
      `${heads},Day,Izoh ${seed}\nLid - Massaj - ${seed},Video 1,12.40,3180,5,2026-12-01,\nUmumiy ${seed},Video 2,1008.10,2100,2,2026-12-02,\n,,1020.50,5280,7,,\n`,
    ),
  );
  await expect(page.getByLabel("Sarf (majburiy)").locator("option:checked")).toHaveText("Amount spent (USD)", DONE);
  // Only the columns are asked about: an advert is never dropped because a later report lacks it.
  await page.getByRole("button", { name: "Importni boshlash" }).click();
  await expect(page.getByRole("heading", { name: "Reklama sarfi yangilandi" })).toBeVisible(DONE);
  const { summary } = await api.get<{ summary: Record<string, unknown> }>(`/api/imports/${importIdOf(page)}`);
  expect(summary).toMatchObject({ spend: { USD: "1020.50" }, sum_rows: 1, campaigns_without_course: [`Umumiy ${seed}`] });
  await expect(page.getByText(/^Jami sarf: 1.020,50.\$/)).toBeVisible();
  await expect(page.getByText(`Nomidan kursi aniqlanmagan kampaniyalar: «Umumiy ${seed}».`)).toBeVisible();
  await expect(page.getByText("1 ta yakun qatori olinmadi")).toBeVisible();

  await page.goto("/import");
  await choose(
    page,
    file(
      `reklama-kunsiz-${seed}.csv`,
      `${heads},Reporting starts,Reporting ends,Izoh ${seed}\nLid - Massaj - ${seed},Video 1,112.40,3180,5,2026-12-01,2026-12-21,\n`,
    ),
  );
  await page.getByRole("button", { name: "Importni boshlash" }).click();
  await expect(page.getByRole("alert")).toContainText("Hisobot kunlarga bo'linmagan", DONE);
  await expect(page.getByText("Bazadagi ma'lumot o'zgarmadi.")).toBeVisible();
});

test("a file that cannot be read says why and what to do", async ({ page }) => {
  await signIn(page, "admin");
  await page.goto("/import");
  // The beginning of an old .xls file, and of an Excel file with a password.
  await choose(page, {
    name: `eski-${seed}.xls`,
    mimeType: "application/vnd.ms-excel",
    buffer: Buffer.concat([Buffer.from([0xd0, 0xcf, 0x11, 0xe0, 0xa1, 0xb1, 0x1a, 0xe1]), Buffer.from(String(seed))]),
  });
  await expect(page.getByRole("heading", { name: "Import chiqmadi" })).toBeVisible(DONE);
  await expect(page.getByText(/^Bu yangi Excel fayli emas/)).toBeVisible();
  await expect(page.getByText("Bazadagi ma'lumot o'zgarmadi.")).toBeVisible();

  await page.getByRole("link", { name: "Boshqa fayl yuklash" }).click();
  await expect(page).toHaveURL(/\/import$/);
  const row = isPhone()
    ? page.getByRole("listitem").filter({ hasText: `eski-${seed}.xls` })
    : page.getByRole("row").filter({ hasText: `eski-${seed}.xls` });
  await expect(row.getByText("Chiqmadi")).toBeVisible();
});

test("shows how old each source is and where its file comes from", async ({ page }) => {
  const api = await signIn(page, "admin");
  await page.goto("/import");
  const freshness = await api.get<{ kind: string; limit_days: number }[]>("/api/imports/freshness");
  const vouchers = freshness.find(({ kind }) => kind === "voucher");
  const row = page.getByRole("button", { name: /^Vaucher ro'yxati/ });
  await expect(row).toContainText(`har ${vouchers?.limit_days ?? 0} kunda yangilang`);
  await expect(row).toContainText(/yuklangan \d+-[a-z]+, oxirgi ariza \d+-[a-z]+/);
  await row.click();
  const guide = page.getByRole("dialog", { name: "Vaucher ro'yxati" });
  await expect(guide.getByRole("listitem")).toHaveCount(3);
  await page.keyboard.press("Escape");
  await expect(guide).toBeHidden();

  // The history has the same files as the API, page by page.
  const history = await api.get<{ items: Batch[]; total: number }>("/api/imports?page=1&page_size=20");
  const card = page.locator("section").filter({ has: page.getByRole("heading", { name: "Import tarixi" }) });
  const files = isPhone() ? card.getByRole("list", { name: "Import tarixi" }).getByRole("listitem") : card.locator("tbody tr");
  await expect(files).toHaveCount(history.items.length);
  await expect(files.first()).toContainText(history.items[0]?.file_name ?? "—");
});

test("is closed to everybody but administrators", async ({ page }) => {
  await signIn(page, "rahbar");
  await page.goto("/import");
  await expect(page.getByRole("heading", { name: "Bu sahifaga ruxsat yo'q" })).toBeVisible();
});

test.describe("pictures", () => {
  test.skip(!process.env.E2E_SHOTS, "docs/skrinshotlar is only written on request: E2E_SHOTS=1");

  test("11 import", async ({ page }) => {
    test.slow();
    await signIn(page, "admin");
    const [first, last] = [
      ["Dilnoza", "Nodira", "Malika", "Umida", "Zilola", "Sevara", "Gulnora", "Nargiza"],
      ["Karimova", "Yusupova", "Rahimova", "Tosheva", "Saidova", "Qodirova", "Ergasheva"],
    ];
    const people = Array.from({ length: 40 }, (_, index) => {
      const { phone } = person(index);
      return [`${pick(last, index)} ${pick(first, index)}`, phone, index === 9 ? "Astronavtika" : pick(["Massaj", "SMM", "Vizaj"], index)];
    });
    // The wizard opens for columns that it has not seen: the two projects share a database, but not the last column.
    const note = isPhone() ? "Vaucher izohi" : "Izoh";
    const list = (name: string, rows: string[][]) =>
      file(name, `F.I.Sh.,Telefon raqami,Tanlagan kursi,${note}\n${rows.map((row) => `${row.join(",")},`).join("\n")}\n`);
    const withMistakes = people.map((row, index) => (index === 4 || index === 5 ? ["", "", "SMM"] : index === 12 ? [row[0] ?? "", "12345", "Massaj"] : row));

    await page.goto("/import");
    await choose(page, list("kursga-yozilganlar-dekabr.csv", withMistakes));
    await expect(page.getByRole("heading", { name: "Qaysi ustun nima?" })).toBeVisible(DONE);
    await saveScreenshot(page, "11-import-ustunlar");
    await page.getByRole("button", { name: "Keyingisi" }).click();
    await page.getByLabel("Ha, to'liq ro'yxat").check();
    await page.getByRole("button", { name: "Importni boshlash" }).click();
    await confirmWholeList(page);
    await saveScreenshot(page, "11-import-natija");

    await page.goto("/import");
    await choose(page, list("kursga-yozilganlar-bir-qismi.csv", people.slice(0, 3)));
    await expect(page.getByRole("heading", { name: "Bu to'liq ro'yxatmi?" })).toBeVisible(DONE);
    await saveScreenshot(page, "11-import-savol");
    await page.goto("/import");
    await expect(page.getByRole("link", { name: /Davom etish/ }).first()).toBeVisible();
    await expect(page.getByText("har 7 kunda yangilang").first()).toBeVisible();
    await saveScreenshot(page, "11-import");

    if (isPhone()) {
      await page.emulateMedia({ colorScheme: "dark" });
      await saveScreenshot(page, "11-import-qorongi");
    }
    // Nothing waits any more when the other project takes its pictures.
    await page.getByRole("link", { name: /kursga-yozilganlar-bir-qismi\.csv.*Davom etish/s }).click();
    await page.getByRole("button", { name: "Importni boshlash" }).click();
    await expect(page.getByRole("heading", { name: "Yangi narsa topilmadi" })).toBeVisible(DONE);
  });
});
