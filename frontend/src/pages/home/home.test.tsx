import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { Schema } from "@/api/types";
import type { OpenLink } from "@/hooks/useOpenLink";
import { renderApp } from "@/test-utils";
import HomePage from "../HomePage";
import { alertLink, describeAlert, describeCost, describeVoucher, topItems } from "./describe";
import { firstFigure, knownDays, leadsToday, nameFigure } from "./figures";
import { funnelGroups, NOW, operatorOverview, overview } from "./sample";

beforeEach(() => vi.setSystemTime(NOW));
afterEach(() => vi.useRealTimers());

/** Numbers and their units are joined by non-breaking spaces; the tests are easier to read without them. */
const plain = (text: string | null | undefined) => (text ?? "").replaceAll("\u00a0", " ");

describe("the first figure", () => {
  const today = "2026-12-22";

  test("no lead today is a zero when the data reaches into today, and unknown when it ends before", () => {
    expect(leadsToday(9, "2026-12-22T04:30:00Z", today)).toBe(9);
    expect(leadsToday(null, "2026-12-22T04:30:00Z", today)).toBe(0);
    expect(leadsToday(null, "2026-12-21T13:02:00Z", today)).toBeNull();
    expect(leadsToday(null, null, today)).toBeNull();
  });

  const days = [
    { day: "2026-12-19", count: 47 },
    { day: "2026-12-20", count: 0 },
    { day: "2026-12-21", count: 41 },
    { day: "2026-12-22", count: 0 },
  ];

  test("is about today as soon as something of today is known, also when it is zero", () => {
    const figure = firstFigure(0, days, today);
    expect(figure).toEqual({ day: today, count: 0, isToday: true });
    expect(knownDays(days, figure)).toHaveLength(4);
    expect(nameFigure("leads_of", figure, "2026-12-22T04:30:00Z", today)).toBe("Bugungi lidlar, 09:30 gacha");
  });

  test("falls back to the latest day with data, and the charts end there", () => {
    const figure = firstFigure(null, days, today);
    expect(figure).toEqual({ day: "2026-12-21", count: 41, isToday: false });
    expect(knownDays(days, figure).map(({ day }) => day)).toEqual(["2026-12-19", "2026-12-20", "2026-12-21"]);
    expect(nameFigure("leads_of", figure, "2026-12-21T13:02:00Z", today)).toBe("Kechagi lidlar, 18:02 gacha");
    expect(nameFigure("work_of", { ...figure, day: "2026-12-19" }, "2026-12-21T13:02:00Z", today)).toBe(
      "19-dekabr kuni ishlov berildi",
    );
  });

  test("is a dash when no day is known", () => {
    const figure = firstFigure(null, [], today);
    expect(figure.count).toBeNull();
    expect(knownDays(days, figure)).toEqual([]);
  });
});

describe("alerts", () => {
  type Alert = Schema<"Alert">;
  const alert = (code: Alert["code"], count: number | null, params: Alert["params"]): Alert => ({
    code,
    count,
    params,
    severity: "warning",
    target: "leads",
  });

  test.each<[Alert, string]>([
    [alert("students_not_admitted", 27, { groups: 9 }), "27 ta o'quvchi imtihonga qo'yilmaydi, soati yetmagan (9 ta guruhda)"],
    [
      alert("students_cannot_reach", 8, { groups: 3 }),
      "8 ta o'quvchining soati endi hamma darsga kelsa ham yetmaydi (3 ta guruhda)",
    ],
    [
      alert("students_behind_pace", 1204, { groups: 40 }),
      "1 204 ta o'quvchi hozirgidek qatnashsa, imtihonga qo'yilmaydi (40 ta guruhda)",
    ],
    [alert("neglected_leads", 10, { hours: 1.5 }), "10 ta lidga 1,5 ish soatidan beri hech kim javob bermagan"],
    [alert("import_failed", 2, { source: "voucher" }), "2 ta fayl yuklanmay qoldi: Vaucher ro'yxati"],
    [alert("import_failed", 1, {}), "1 ta fayl yuklanmay qoldi: turi aniqlanmagan fayl"],
    [alert("import_stale", null, { source: "ads", days: 12 }), "12 kundan beri yangilanmagan: Reklama sarfi"],
    [alert("import_missing", null, { source: "attendance" }), "Hali yuklanmagan: Davomat"],
    [alert("unrecognized_cards", 43, { share: 0.0632 }), "43 ta kartochkani panel o'qiy olmadi (30 kunda, 6,3%)"],
    [alert("unknown_courses", 57, { share: 0.08 }), "57 ta lidning kursi tanilmadi (30 kunda, 8%)"],
  ])("%o reads as a sentence", (given, sentence) => {
    const { number, text } = describeAlert(given);
    expect(plain([number, text].filter(Boolean).join(" "))).toBe(sentence);
  });

  test("each leads to the list with exactly these rows", () => {
    const link: OpenLink = (path, extra = {}) => `${path}?${new URLSearchParams(extra).toString()}`;
    expect(alertLink({ code: "neglected_leads", target: "leads" }, link)).toBe("/lidlar?neglected=true");
    expect(alertLink({ code: "unrecognized_cards", target: "leads" }, link)).toBe("/lidlar?period=30d&unrecognized=true");
    expect(alertLink({ code: "students_not_admitted", target: "groups" }, link)).toBe("/guruhlar?mark=not_admitted");
    expect(alertLink({ code: "students_cannot_reach", target: "groups" }, link)).toBe("/guruhlar?mark=impossible");
    expect(alertLink({ code: "students_behind_pace", target: "groups" }, link)).toBe("/guruhlar?mark=pace");
  });
});

describe("the price of a lead", () => {
  const { period } = overview;
  const cost = (change: Partial<Schema<"CostTile">>) =>
    describeCost({ costs: [], reason: null, first_day: period.first_day, last_day: period.last_day, ...change }, period);
  const usd = { currency: "USD", spend: "222.30", value: "0.75", previous: null, change: null };

  test("stands beside what was spent", () => {
    expect(cost({ costs: [usd] })).toEqual({ value: "0,75", unit: "$", note: "jami 222,30\u00a0$ sarflandi" });
  });

  test("names the days when the reports do not cover the whole period", () => {
    expect(plain(cost({ costs: [usd], last_day: "2026-12-20" }).note)).toBe("16–20-dekabr: jami 222,30 $");
  });

  test("does not add up currencies", () => {
    const uzs = { ...usd, currency: "UZS", value: "9300" };
    expect(plain(cost({ costs: [usd, uzs] }).note)).toBe("jami 222,30 $ sarflandi, yana 9 300 so'm");
  });

  test("is a dash with a reason, never a zero", () => {
    expect(cost({ costs: [{ ...usd, value: null }] }).value).toBe("—");
    expect(cost({ reason: "no_data", first_day: null, last_day: null })).toEqual({
      value: "—",
      unit: "",
      note: "bu davr uchun reklama sarfi yuklanmagan",
    });
    expect(cost({ reason: "not_attributable" }).note).toBe("bu filtr bo'yicha hisoblab bo'lmaydi");
  });
});

test("the share in the voucher system never stands without what is to be checked", () => {
  const tile = overview.tiles.voucher_coverage;
  expect(describeVoucher(tile)).toBe("124 tadan 60 tasi tekshirilsin");
  expect(describeVoucher({ ...tile, to_check: 0 })).toBe("124 ta lid");
  expect(describeVoucher({ ...tile, found: null, to_check: null })).toBe("vaucher ro'yxati yuklanmagan");
  expect(describeVoucher({ ...tile, leads: null, found: null })).toBe("");
});

test("many courses are folded, the unrecognised ones are not hidden among them", () => {
  const groups = funnelGroups([
    [1, "Buxgalteriya", 10],
    [null, null, 12],
    [2, "Massaj", 30],
    [3, "SMM", 8],
    [4, "Vizaj", 7],
    [5, "Tikuvchilik", 6],
    [6, "Pazandachilik", 3],
    [7, "Elektromontyor", 2],
  ]);
  const items = topItems(groups, "course", (id) => `#${id}`);
  expect(items.map(({ name, value, to }) => [name, value, to])).toEqual([
    ["Massaj", 30, "#2"],
    ["Buxgalteriya", 10, "#1"],
    ["SMM", 8, "#3"],
    ["Vizaj", 7, "#4"],
    ["Tikuvchilik", 6, "#5"],
    ["Tanilmagan kurs", 12, "#0"],
    ["Boshqalar", 5, undefined],
  ]);
  // Six: the last one is named, because "everything else" would be this one alone
  expect(topItems(groups.slice(0, 7), "course", String).map(({ name }) => name)).not.toContain("Boshqalar");
});

describe("the page", () => {
  const QUERY = "from=2026-12-16&to=2026-12-22";
  const courses = { period: overview.period, stages: [], groups: funnelGroups([[3, "Massaj", 30], [1, "Buxgalteriya", 10]]) };
  const data = {
    [`/api/overview?${QUERY}`]: overview,
    [`/api/funnel?${QUERY}&group_by=course`]: courses,
    [`/api/funnel?${QUERY}&group_by=district`]: { ...courses, groups: funnelGroups([[7, "Yunusobod", 25]]) },
  };
  /** Where the tile, bar or alert with this text leads, and everything that is written in it. */
  const at = (text: string) => {
    const box = screen.getByText(text).closest("a");
    return [box?.getAttribute("href"), plain(box?.textContent)];
  };

  test("answers the five questions, and every figure leads to its page", () => {
    renderApp(<HomePage />, { data });
    // 1. How many leads, for which course, from which district
    expect(at("Bugungi lidlar, 09:30 gacha")).toEqual([
      "/lidlar?period=today",
      "Bugungi lidlar, 09:30 gacha9kecha 40 ta, 7 kunda 249 ta",
    ]);
    expect(at("Massaj")).toEqual(["/lidlar?course_id=3", "Massaj3075%"]);
    expect(at("Yunusobod")).toEqual(["/lidlar?district_id=7", "Yunusobod25100%"]);
    // 2. How the operators worked, and which leads nobody has called
    expect(at("Ishlov berilgan")).toEqual([
      "/operatorlar",
      "Ishlov berilgan96%oldingi davrdan 1,5 foiz punktiga kam",
    ]);
    expect(at("Qarovsiz lidlar")).toEqual(["/lidlar?neglected=true", "Qarovsiz lidlar77 kunda kelganlardan"]);
    expect(at("Shu hafta «keladi»")).toEqual([
      "/lidlar?period=this_week&status=keladi",
      "Shu hafta «keladi»12shu hafta kelganlardan, bir hafta oldin 20 ta",
    ]);
    // 3. Who is in the voucher system
    expect(at("Vaucher tizimida bor")).toEqual(["/vaucher", "Vaucher tizimida bor50%124 tadan 60 tasi tekshirilsin"]);
    // 4. Who will not take the exam
    expect(at("Imtihonga qo'yilmaydi")).toEqual(["/guruhlar?mark=not_admitted", "Imtihonga qo'yilmaydi27"]);
    // 5. What one lead cost
    expect(at("Bitta lid narxi")).toEqual(["/reklama", "Bitta lid narxi0,50$jami 123,40 $ sarflandi"]);
  });

  test("all districts are one tap away, without leaving the page", async () => {
    const all = Array.from({ length: 12 }, (_, index) => [index + 1, `Tuman ${index + 1}`, 40 - index] as const);
    const districts = { ...courses, groups: funnelGroups([...all, [null, null, 3]]) };
    renderApp(<HomePage />, { data: { ...data, [`/api/funnel?${QUERY}&group_by=district`]: districts } });
    const card = screen.getByRole("heading", { name: "Lidlar qaysi tumandan" }).closest("section") as HTMLElement;
    const names = () => within(card).getAllByRole("listitem").length;
    expect(names()).toBe(5 + 2); // and "Tanilmagan tuman", "Boshqalar"
    await userEvent.click(within(card).getByRole("button", { name: "Hammasi" }));
    expect(names()).toBe(12 + 1);
    expect(within(card).queryByText("Boshqalar")).not.toBeInTheDocument();
    expect(within(card).getByText("Tuman 12").closest("a")).toHaveAttribute("href", "/lidlar?district_id=12");
  });

  test("links keep the filters of the page", () => {
    const address = "period=30d&course_id=3";
    renderApp(<HomePage />, {
      at: `/?${address}`,
      data: { "/api/overview?from=2026-11-23&to=2026-12-22&course_id=3": overview },
    });
    expect(at("Qarovsiz lidlar")[0]).toBe(`/lidlar?${address}&neglected=true`);
    const results = screen.getByRole("heading", { name: "Qo'ng'iroqlar natijasi" }).closest("section");
    expect(within(results as HTMLElement).getByRole("link", { name: /^Rad etdi/ })).toHaveAttribute(
      "href",
      `/lidlar?${address}&status=rad_etdi`,
    );
    // With one course chosen a comparison of courses would be a single bar
    expect(screen.queryByRole("heading", { name: "Lidlar qaysi kursga" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Lidlar qaysi tumandan" })).toBeInTheDocument();
  });

  test("an alert that this user cannot act on is told without a dead link", () => {
    const stale = "kundan beri yangilanmagan: Vaucher ro'yxati";
    const { unmount } = renderApp(<HomePage />, { data });
    expect(at(stale)[0]).toBeUndefined();
    unmount();
    renderApp(<HomePage />, { data, role: "admin" });
    expect(at(stale)).toEqual(["/import", `9 ${stale}`]);
  });

  test("says so when nothing needs attention", () => {
    renderApp(<HomePage />, { data: { ...data, [`/api/overview?${QUERY}`]: { ...overview, alerts: [] } } });
    expect(screen.getByText("Hozircha e'tibor talab qiladigan narsa yo'q.")).toBeInTheDocument();
  });

  test("in the morning, before the file of today, shows yesterday under its own name", () => {
    const tiles = { ...overview.tiles, today_leads: { value: null, previous: 40, change: null } };
    const series = overview.series.map((day, index) => (index === 29 ? { ...day, leads: 0, keladi: 0 } : day));
    const morning = { ...overview, as_of: "2026-12-21T13:02:00Z", tiles, series };
    renderApp(<HomePage />, { data: { ...data, [`/api/overview?${QUERY}`]: morning } });
    expect(at("Kechagi lidlar, 18:02 gacha")).toEqual([
      "/lidlar?period=yesterday",
      "Kechagi lidlar, 18:02 gacha40bugungi ma'lumot hali yuklanmagan, 7 kunda 249 ta",
    ]);
  });

  test("the figures of a chosen operator have no link to a page that would show those of everybody", () => {
    const answer = { ...overview, work: operatorOverview.work };
    renderApp(<HomePage />, { at: "/?operator_id=3", data: { [`/api/overview?${QUERY}&operator_id=3`]: answer } });
    expect(at("7 kunda ishlov berildi")[0]).toBe("/lidlar?operator_id=3&by=work");
    expect(at("Vaucher tizimida bor")[0]).toBeUndefined();
  });

  test("the chart switches between a week and a month", async () => {
    renderApp(<HomePage />, { data });
    await userEvent.click(screen.getByRole("button", { name: "Jadval" }));
    const rows = () => within(screen.getByRole("table")).getAllByRole("row").slice(1);
    expect(rows()).toHaveLength(30);
    await userEvent.click(screen.getByRole("radio", { name: "7 kun" }));
    expect(rows()).toHaveLength(7);
    expect(rows().at(-1)).toHaveTextContent("22-dekabr, seshanba27");
  });

  test("an operator sees the own work and no way to closed pages", () => {
    renderApp(<HomePage />, { role: "operator", data: { [`/api/overview?${QUERY}`]: operatorOverview } });
    expect(at("Bugun ishlov berildi, 09:30 gacha")).toEqual([
      "/lidlar?period=today&by=work",
      "Bugun ishlov berildi, 09:30 gacha5kecha 12 ta",
    ]);
    expect(at("7 kunda ishlov berildi")).toEqual([
      "/lidlar?by=work",
      "7 kunda ishlov berildi47oldingi davrdan 19% kam",
    ]);
    expect(at("O'rtacha javob vaqti")).toEqual(["/operatorlar", "O'rtacha javob vaqti42 daqiqaish vaqti hisobida"]);
    expect(at("Vaucher tizimida bor")[0]).toBeUndefined();
    for (const name of [/Qarovsiz/, /Imtihonga/, /narxi/, /E'tibor/, /qaysi kursga/]) {
      expect(screen.queryByText(name)).not.toBeInTheDocument();
    }
    const open = ["/", "/lidlar", "/operatorlar"];
    for (const link of screen.getAllByRole("link")) {
      expect(open).toContain(link.getAttribute("href")?.split("?")[0]);
    }
  });

  test("an empty panel says what to upload first", () => {
    const missing: Schema<"Alert"> = {
      code: "import_missing",
      severity: "info",
      count: null,
      params: { source: "telegram" },
      target: "import",
    };
    const empty = { ...overview, as_of: null, series: [], statuses: null, alerts: [missing] };
    renderApp(<HomePage />, { role: "admin", data: { [`/api/overview?${QUERY}`]: empty } });
    expect(screen.getByRole("heading", { name: "Hali lid yo'q" })).toBeInTheDocument();
    expect(at("Hali yuklanmagan: Lidlar (Telegram)")[0]).toBe("/import");
    expect(screen.queryByText(/Bugungi lidlar/)).not.toBeInTheDocument();
  });
});
