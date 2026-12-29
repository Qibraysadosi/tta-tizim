import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { Meta } from "@/api/meta";
import type { Schema } from "@/api/types";
import { addDays } from "@/lib/dates";
import { renderApp, showWideLayout } from "@/test-utils";
import AdsPage from "../AdsPage";
import { type Ads, describePeople, priceChange } from "./prices";

beforeEach(() => vi.setSystemTime(new Date("2026-12-22T04:41:00Z")));
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const plain = (text: string | null | undefined) => text?.replaceAll("\u00a0", " ");

const meta: Meta = {
  organization: null,
  courses: [{ id: 3, name: "Massaj", is_active: true }],
  districts: [],
  sources: [
    { id: 1, name: "Meta forma" },
    { id: 3, name: "Sayt" },
  ],
  operators: [],
  first_day: "2026-07-01",
  last_day: "2026-12-22",
  has_work: true,
  freshness: [{ kind: "ads", last_import_at: "2026-12-22T04:00:00Z", data_until: null, as_of: null, is_stale: false, limit_days: 3 }],
};

const dollars = { currency: "USD", spend: "30.00", per_lead: "3.75", per_keladi: "10.00", per_voucher: "15.00" };
const sums = { currency: "UZS", spend: "480000.00", per_lead: "60000.00", per_keladi: "160000.00", per_voucher: "240000.00" };
const whole = (first_day: string, last_day: string) => ({ first_day, last_day, gaps: [], reason: null });

const massage: Schema<"Campaign"> = {
  campaign: "Lid | Massaj",
  ad_set: null,
  currency: "USD",
  spend: "20.00",
  impressions: 2000,
  clicks: 100,
  click_rate: 0.05,
  reported_leads: 6,
  per_reported_lead: "3.33",
};
const vizaj: Schema<"Campaign"> = {
  ...massage,
  campaign: "Lid | Vizaj",
  spend: "10.00",
  reported_leads: null,
  per_reported_lead: null,
};

/** A week with 30 $ and 8 leads: the example of docs/KORSATKICHLAR.md. */
const week: Ads = {
  period: { first_day: "2026-12-16", last_day: "2026-12-22" },
  previous_period: { first_day: "2026-12-09", last_day: "2026-12-15" },
  summary: { costs: [dollars], ...whole("2026-12-16", "2026-12-22") },
  previous: { costs: [{ ...dollars, spend: "24.00", per_lead: "3.75", per_keladi: "8.00" }], ...whole("2026-12-09", "2026-12-15") },
  leads: { leads: 8, keladi: 3, found: 2, to_check: 1, several: 1 },
  days: Array.from({ length: 7 }, (_, index) => ({ day: addDays("2026-12-16", index), leads: 1, spend: { USD: "4.00" } })),
  campaigns: [massage, vizaj],
};

const DAYS = "from=2026-12-16&to=2026-12-22";

interface Options {
  at?: string;
  query?: string;
  role?: "admin" | "rahbar";
  about?: Meta;
}

function open(answer: Ads, { at = "/reklama", query = DAYS, role = "rahbar", about = meta }: Options = {}) {
  return renderApp(<AdsPage />, { at, role, data: { "/api/meta": about, [`/api/ads?${query}`]: answer } });
}

/** Text of the tile with this name. */
const tile = (name: string) => plain(screen.getByText(name).parentElement?.parentElement?.textContent);

describe("the price of one person", () => {
  test("comes first, with the number of people behind it and the change since the week before", () => {
    open(week);
    expect(tile("Bitta «keladi» narxi")).toBe("Bitta «keladi» narxi10$3 ta lid «keladi» holatidaoldingi davrdan 25% qimmat");
    expect(tile("Bitta lid narxi")).toBe("Bitta lid narxi3,75$8 ta lido'zgarmagan");
    expect(screen.queryByText(/reklama faylida yo'q yoki lidlari yuklanmagan/)).not.toBeInTheDocument();
  });

  test("a dearer person stands in the colour of a bad change, a cheaper one in that of a good one", () => {
    const cheaper = { ...week.previous, costs: [{ ...dollars, per_lead: "5.00", per_keladi: "8.00" }] };
    open({ ...week, previous: cheaper });
    expect(screen.getByText("25% qimmat")).toHaveClass("text-danger");
    expect(screen.getByText("25% arzon")).toHaveClass("text-success");
  });

  test("is not compared when a part of it is in another currency", () => {
    const { unmount } = open({ ...week, summary: { ...week.summary, costs: [dollars, sums] } });
    expect(tile("Bitta «keladi» narxi")).not.toMatch(/qimmat|arzon|davrdan/);
    unmount();
    open({ ...week, previous: { ...week.previous, costs: [dollars, sums] } });
    expect(tile("Bitta «keladi» narxi")).not.toMatch(/qimmat|arzon|davrdan/);
  });

  test("of a voucher says how many answers are doubtful, and is not compared then", () => {
    open(week);
    expect(tile("Bitta vaucher narxi")).toBe(
      "Bitta vaucher narxi15$2 ta lid1 tasi tekshirilsin, 1 tasida bir nechta nomzod",
    );
  });

  test("is a dash with a reason when there is nobody to divide by", () => {
    const texts = (leads: Ads["leads"]) =>
      (["per_lead", "per_keladi", "per_voucher"] as const).map((price) => plain(describePeople(leads, price)));
    expect(texts(null)).toEqual(Array(3).fill("bu kunlarda lid kelmagan"));
    expect(texts({ leads: 1240, keladi: 0, found: null, to_check: null, several: null })).toEqual([
      "1 240 ta lid",
      "hali hech kim «keladi» holatida emas",
      "vaucher ro'yxati yuklanmagan",
    ]);
    expect(texts({ leads: 5, keladi: 1, found: 0, to_check: 0, several: 0 })[2]).toBe("vaucher tizimida hech kim topilmadi");
    expect(texts({ leads: 5, keladi: null, found: 0, to_check: 0, several: 0 })[1]).toBe("muhokama guruhi yuklanmagan");

    open({ ...week, summary: { ...week.summary, costs: [{ ...dollars, per_keladi: null }] }, leads: { leads: 8, keladi: 0, found: 2, to_check: 0, several: 0 } });
    expect(tile("Bitta «keladi» narxi")).toBe("Bitta «keladi» narxi—hali hech kim «keladi» holatida emas");
  });

  test("changes in whole percents: prices are known in cents only", () => {
    expect(priceChange("2.43", "2.38")).toBe(0.02);
    expect(priceChange("0.76", "0.80")).toBe(-0.05);
    expect([priceChange("2.43", null), priceChange(null, "2.43"), priceChange("2.43", "0.00"), priceChange("2.43", undefined)]).toEqual(
      [null, null, null, null],
    );
  });

  test("of less than a week is not compared: yesterday differs by chance, and today is hardly worked on", () => {
    const today = { first_day: "2026-12-22", last_day: "2026-12-22" };
    open(
      { ...week, period: today, summary: { ...week.summary, ...today }, days: week.days.slice(-1) },
      { at: "/reklama?period=today", query: "from=2026-12-22&to=2026-12-22" },
    );
    expect(tile("Bitta «keladi» narxi")).toBe("Bitta «keladi» narxi10$3 ta lid «keladi» holatida");
    expect(screen.queryByText(/^oldingi davrda /)).not.toBeInTheDocument();
    // One bar would say no more than the figure beside the title
    expect(screen.queryByRole("button", { name: "Jadval" })).not.toBeInTheDocument();
  });
});

describe("the days", () => {
  test("a report that ends early: the page says which days its figures are about, and does not compare the sums", () => {
    open({ ...week, summary: { ...week.summary, last_day: "2026-12-20" } });
    expect(screen.getByText("Faqat 16–20-dekabr bo'yicha: qolgan kunlar reklama faylida yo'q yoki lidlari yuklanmagan.")).toBeInTheDocument();
    expect(screen.queryByText(/^oldingi davrda /)).not.toBeInTheDocument();
  });

  test("days between two reports that no file covers: the page names them, and does not compare the sums", () => {
    const gaps = [{ first_day: "2026-12-18", last_day: "2026-12-20" }];
    const { unmount } = open({ ...week, summary: { ...week.summary, gaps } });
    // Not "the report was not uploaded": days on which adverts were paused may have no row in any file
    const note =
      "18–20-dekabr reklama fayllarida yo'q, shu kunlarning lidlari ham hisobga olinmadi. Reklama to'xtatilgan bo'lsa, oldingi va keyingi kunlarni ham olgan bitta hisobot yuklang.";
    expect(screen.getByText(note)).toBeInTheDocument();
    expect(screen.queryByText(/^oldingi davrda /)).not.toBeInTheDocument();
    unmount();
    open({ ...week, summary: { ...week.summary, last_day: "2026-12-21", gaps } });
    expect(screen.getByText(`Faqat 16–21-dekabr bo'yicha: qolgan kunlar reklama faylida yo'q yoki lidlari yuklanmagan. ${note}`)).toBeInTheDocument();
  });

  test("the sum stands beside the one before; the chart is also a table, and a day without a report is a dash", async () => {
    const [first, ...others] = week.days;
    if (!first) throw new Error("a week has days");
    open({ ...week, days: [{ ...first, spend: { USD: null } }, ...others] });
    expect(plain(screen.getByText(/^oldingi davrda /).textContent)).toBe("oldingi davrda 24 $");
    expect(plain(screen.getByRole("heading", { name: "Sarf" }).closest("header")?.textContent)).toContain("30 $");
    await userEvent.click(screen.getByRole("button", { name: "Jadval" }));
    const rows = within(screen.getByRole("table")).getAllByRole("row").map((row) => plain(row.textContent));
    expect(rows).toHaveLength(1 + 7);
    expect(rows.slice(1, 3)).toEqual(["16-dekabr, chorshanba—", "17-dekabr, payshanba4 $"]);
  });
});

test("currencies are never added up: the second price stands beside the first with a plus", () => {
  open({
    ...week,
    summary: { ...week.summary, costs: [dollars, sums] },
    days: week.days.map((day) => ({ ...day, spend: { USD: "4.00", UZS: "68571.00" } })),
    campaigns: [massage, { ...massage, currency: "UZS", spend: "480000.00", per_reported_lead: "80000.00" }],
  });
  expect(tile("Bitta «keladi» narxi")).toBe(
    "Bitta «keladi» narxi10$+ 160 000 so'm3 ta lid «keladi» holatida",
  );
  const cards = screen.getAllByRole("heading", { name: "Sarf" }).map((heading) => plain(heading.closest("header")?.textContent));
  expect(cards).toEqual(["Sarfoldingi davrda 24 $30 $", "Sarf480 000 so'm"]);
  // Dollars and so'm cannot be put in an order, counts can
  const sorting = within(screen.getByRole("combobox", { name: "Saralash" })).getAllByRole("option");
  expect(sorting.map((option) => option.textContent)).not.toContain("Saralash: Sarf");
  expect(sorting.map((option) => option.textContent)).toContain("Saralash: Kabinet lidlari");
});

describe("campaigns", () => {
  test("a phone shows what was spent and the price of a lead; a tap opens the rest", async () => {
    open(week);
    const [first, second] = within(screen.getByRole("list", { name: "Kampaniyalar" })).getAllByRole("listitem");
    if (!first || !second) throw new Error("two campaigns were expected");
    expect(plain(first.querySelector("summary")?.textContent)).toBe("Lid | Massaj20 $Kabinet lidi narxi3,33 $");
    expect(within(first).getByText("Bosish ulushi")).not.toBeVisible();
    await userEvent.click(within(first).getByText("Lid | Massaj"));
    expect(plain(within(first).getByText("Bosish ulushi").closest("dl")?.textContent)).toBe(
      "Kabinet lidlari6Ko'rsatishlar2 000Bosishlar100Bosish ulushi5%",
    );
    // A report without such a column: not a zero
    expect(plain(second.textContent)).toContain("Kabinet lidi narxi—Kabinet lidlari—");
  });

  test("the wide layout is a table, the most expensive first, and any column can be put in order", async () => {
    showWideLayout();
    open(week);
    const table = screen.getByRole("table", { name: "Kampaniyalar" });
    const names = () => within(table).getAllByRole("row").slice(1).map((row) => within(row).getAllByRole("cell")[0]?.textContent);
    expect(within(table).getAllByRole("columnheader").map((header) => header.textContent)).toEqual([
      "Kampaniya",
      "Sarf",
      "Kabinet lidi narxi",
      "Kabinet lidlari",
      "Ko'rsatishlar",
      "Bosishlar",
      "Bosish ulushi",
    ]);
    expect(names()).toEqual(["Lid | Massaj", "Lid | Vizaj"]);
    await userEvent.click(within(table).getByRole("button", { name: "Sarf" }));
    expect(names()).toEqual(["Lid | Vizaj", "Lid | Massaj"]);
  });
});

test("only the filters that adverts know go to the API; the others wait in the address for the next page", async () => {
  const calls: string[] = [];
  vi.stubGlobal("fetch", (path: string) => {
    calls.push(path);
    return Promise.resolve(Response.json(week));
  });
  const { router } = renderApp(<AdsPage />, {
    at: "/reklama?course_id=3&district_id=11&source_id=1&operator_id=5",
    data: { "/api/meta": meta },
  });
  await waitFor(() => expect(tile("Bitta lid narxi")).toContain("3,75"));
  expect(calls).toEqual([`/api/ads?${DAYS}&course_id=3&source_id=1`]);
  expect(router.state.location.search).toContain("district_id=11");
});

describe("when nothing can be shown, the page says why and offers the way on", () => {
  const nothing = (reason: Schema<"NoSpend">): Ads => {
    const empty = { costs: [], reason, first_day: null, last_day: null, gaps: [] };
    return { ...week, summary: empty, previous: empty, leads: null, days: [], campaigns: [] };
  };
  const title = () => screen.getByRole("heading", { level: 2 }).textContent;

  test.each([
    ["not_attributable", "source_id=3", "Bu manba uchun narx hisoblanmaydi", "Manba filtrini olib tashlash"],
    ["not_attributable", "course_id=0", "Kursi tanilmagan lidlar narxini hisoblab bo'lmaydi", "Kurs filtrini olib tashlash"],
    ["no_data", "course_id=3", "Bu kurs uchun reklama sarfi topilmadi", "Kurs filtrini olib tashlash"],
  ] as const)("%s, %s", async (reason, filter, expected, button) => {
    const { router } = open(nothing(reason), { at: `/reklama?period=today&${filter}`, query: `from=2026-12-22&to=2026-12-22&${filter}` });
    expect(title()).toBe(expected);
    let answer: (response: Response) => void = () => undefined;
    vi.stubGlobal("fetch", () => new Promise<Response>((resolve) => (answer = resolve)));
    await userEvent.click(screen.getByRole("button", { name: button }));
    expect(router.state.location.search).toBe("?period=today");
    // Until the new answer is here, the page does not claim anything about it
    expect(screen.queryByRole("heading", { level: 2 })).not.toBeInTheDocument();
    answer(Response.json(week));
    expect(await screen.findByText("Bitta «keladi» narxi")).toBeInTheDocument();
  });

  test("days that no report covers: a new file is the way on for an administrator", () => {
    const { unmount } = open(nothing("no_data"), { role: "admin" });
    expect(title()).toBe("Bu davr uchun reklama sarfi yo'q");
    expect(screen.getByText(/^16–22-dekabr: shu vaqtda reklama bo'lmagan yoki/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Import sahifasini ochish" })).toHaveAttribute("href", "/import");
    unmount();
    open(nothing("no_data"));
    expect(screen.queryByRole("link", { name: "Import sahifasini ochish" })).not.toBeInTheDocument();
  });

  test("days whose leads are not loaded yet: it is not the money that is missing", () => {
    const { unmount } = open(nothing("leads_not_loaded"), { role: "admin" });
    expect(title()).toBe("Bu kunlarning lidlari hali yuklanmagan");
    expect(screen.getByText(/^16–22-dekabr: reklama sarfi bor, lekin/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Import sahifasini ochish" })).toHaveAttribute("href", "/import");
    unmount();
    // Also for a course: taking the filter away would not bring the leads
    open(nothing("leads_not_loaded"), { at: "/reklama?course_id=3", query: `${DAYS}&course_id=3` });
    expect(title()).toBe("Bu kunlarning lidlari hali yuklanmagan");
  });

  test("no report at all", () => {
    const freshness = [{ kind: "ads" as const, last_import_at: null, data_until: null, as_of: null, is_stale: true, limit_days: 3 }];
    open(nothing("no_data"), { at: "/reklama?course_id=3", query: `${DAYS}&course_id=3`, about: { ...meta, freshness } });
    expect(title()).toBe("Reklama sarfi yuklanmagan");
  });
});
