import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { User } from "@/api/auth";
import type { Schema } from "@/api/types";
import { renderApp, showWideLayout } from "@/test-utils";
import { lead, leadPage } from "../leads/sample";
import OperatorsPage from "../OperatorsPage";
import { chartDays } from "./days";
import OperatorPage from "./OperatorPage";
import { daily, everybody, meta, nothing, NOW, ownWork } from "./sample";

beforeEach(() => vi.setSystemTime(NOW));
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const plain = (text: string | null | undefined) => (text ?? "").replaceAll("\u00a0", " ");

interface Answers {
  table?: Schema<"OperatorTable">;
  leads?: Schema<"LeadPage">;
  days?: Schema<"OperatorsDaily">;
}

/** Answers every question of these pages and remembers it. */
function serve({ table = everybody, leads = leadPage([lead()], 47), days = daily }: Answers = {}): string[] {
  const asked: string[] = [];
  vi.stubGlobal("fetch", (path: string) => {
    asked.push(path);
    const answer = path.startsWith("/api/operators/daily")
      ? days
      : path.startsWith("/api/operators")
        ? table
        : path.startsWith("/api/leads")
          ? leads
          : meta;
    return Promise.resolve(Response.json(answer));
  });
  return asked;
}

test.each([
  ["one day is shown with the week before it", "2026-12-22", "2026-12-22", "2026-12-16"],
  ["a week is a week", "2026-12-16", "2026-12-22", "2026-12-16"],
  ["thirty days are thirty bars", "2026-11-23", "2026-12-22", "2026-11-23"],
  ["a quarter is shown as a whole, by weeks", "2026-10-01", "2026-12-22", "2026-10-01"],
])("the chart: %s", (_, from, to, first) => {
  expect(chartDays({ from, to })).toEqual({ from: first, to });
});

describe("everybody", () => {
  const rows = () => within(screen.getByRole("list", { name: "Kim qancha ishladi" })).getAllByRole("listitem");

  test("the summary counts a lead of two operators once, the rows start with who did most", async () => {
    serve();
    renderApp(<OperatorsPage />, { at: "/operatorlar?period=30d&course_id=3" });
    const total = await screen.findByRole("heading", { name: /ta lidga ishlov berildi/ });
    expect(total).toHaveTextContent("140 ta lidga ishlov berildi");
    expect(plain(total.nextElementSibling?.textContent)).toBe("83 ta izoh, o'rtacha javob vaqti 42 daqiqa (ish vaqti hisobida)");
    // Everywhere else the day is the one on which the lead arrived
    expect(screen.getByText("Ish qilingan kun bo'yicha: lidning o'zi oldinroq kelgan bo'lishi mumkin.")).toBeInTheDocument();

    expect(rows().map((row) => plain(row.textContent))).toEqual([
      expect.stringMatching(/^Barno94.*Keladi 20.*O'rtacha javob 10 daqiqa$/),
      expect.stringMatching(/^Aziza47.*Keladi 12.*O'rtacha javob 42 daqiqa$/),
      expect.stringMatching(/^Noma'lum operator3.*Keladi 1.*O'rtacha javob —$/),
    ]);
    // A strip is as long as the work was much: 94, 47 and 3 leads
    const strips = rows().map((row) => within(row).getByRole("img").style.width);
    expect(strips.map((width) => Math.round(parseFloat(width)))).toEqual([100, 50, 3]);
    // "42 daqiqa" can be a night and a Sunday for the person who waited
    expect(
      screen.getByText("O'rtacha javob faqat ish soatlari bo'yicha: tun va dam olish kunlari sanalmaydi."),
    ).toBeInTheDocument();
    // How soon the centre as a whole answers: the median and nine of ten, by working hours and by the calendar
    const speed = screen.getByRole("heading", { name: "Javob tezligi" }).closest("section") as HTMLElement;
    expect(speed).toHaveTextContent(/Shu davrda birinchi marta javob berilgan \d+ ta lid bo'yicha\./);
    expect(within(speed).getAllByRole("rowheader").map((measure) => measure.textContent)).toEqual([
      "O'rtacha",
      "Yarmi shundan tez",
      "10 tadan 9 tasi shundan tez",
    ]);

    // Every row leads to the page of the operator with the same filters; the unknown one has a page too
    expect(rows().map((row) => within(row).getByRole("link").getAttribute("href"))).toEqual([
      "/operatorlar/2?period=30d&course_id=3",
      "/operatorlar/1?period=30d&course_id=3",
      "/operatorlar/0?period=30d&course_id=3",
    ]);
  });

  test("on a computer the table can be sorted by the time of the answer", async () => {
    showWideLayout();
    serve();
    renderApp(<OperatorsPage />, { at: "/operatorlar" });
    const table = await screen.findByRole("table", { name: "Kim qancha ishladi" });
    const names = () => within(table).getAllByRole("link").map((link) => link.textContent);
    expect(names()).toEqual(["Barno", "Aziza", "Noma'lum operator"]);
    await userEvent.click(within(table).getByRole("button", { name: /O'rtacha javob/ }));
    // Who has no answer time stays at the end whatever the direction
    expect(names().at(-1)).toBe("Noma'lum operator");
    await userEvent.click(within(table).getByRole("button", { name: /O'rtacha javob/ }));
    expect(names().at(-1)).toBe("Noma'lum operator");
  });

  test("a day, a week or a month is one tap; the chart of a day shows the week", async () => {
    const asked = serve();
    const { router } = renderApp(<OperatorsPage />, { at: "/operatorlar?course_id=3" });
    await screen.findByText("ta lidga ishlov berildi");
    const lengths = within(screen.getByRole("group", { name: "Davr" }));
    expect(lengths.getByRole("radio", { name: "Hafta" })).toBeChecked();

    await userEvent.click(lengths.getByRole("radio", { name: "Kun" }));
    expect(router.state.location.search).toBe("?period=today&course_id=3");
    await waitFor(() => expect(asked).toContain("/api/operators?from=2026-12-22&to=2026-12-22&course_id=3"));
    expect(asked).toContain("/api/operators/daily?from=2026-12-16&to=2026-12-22&course_id=3");
  });

  test("leads without a result in the days, and none in the summary, are explained", async () => {
    const explained = () => screen.queryByText(/^«Holatsiz»: shu kuni faqat izoh yozilgan/);
    const [first, ...others] = daily.total;
    if (!first) throw new Error("the sample has no days");
    const commented = { ...first, handled: 25, statuses: { ...first.statuses, none: 5 } };
    serve({ days: { ...daily, total: [commented, ...others] } });
    const { unmount } = renderApp(<OperatorsPage />, { at: "/operatorlar" });
    await waitFor(() => expect(explained()).toBeInTheDocument());
    unmount();

    serve();
    renderApp(<OperatorsPage />, { at: "/operatorlar" });
    const chart = (await screen.findByRole("heading", { name: "Kunlik ish" })).closest("section") as HTMLElement;
    await within(chart).findByRole("button", { name: "Jadval" });
    expect(explained()).not.toBeInTheDocument();
  });

  test("when nobody did anything in the chosen course, the filters can be taken back", async () => {
    serve({ table: nothing });
    const { router } = renderApp(<OperatorsPage />, { at: "/operatorlar?period=30d&course_id=3" });
    expect(await screen.findByRole("heading", { name: "Bu filtr bo'yicha hech narsa yo'q" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Filtrlarni tozalash" }));
    expect(router.state.location.search).toBe("?period=30d");
  });
});

test("without the history of the discussion group the page asks for that file, not for a longer period", () => {
  const data = { "/api/meta": { ...meta, has_work: false }, "/api/operators?from=2026-12-16&to=2026-12-22": nothing };
  const { unmount } = renderApp(<OperatorsPage />, { at: "/operatorlar", role: "admin", data });
  expect(screen.getByRole("heading", { name: "Operatorlar ishi hali yuklanmagan" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Import sahifasini ochish" })).toHaveAttribute("href", "/import");
  expect(screen.queryByText(/Davrni kengaytiring/)).not.toBeInTheDocument();
  unmount();

  renderApp(<OperatorsPage />, { at: "/operatorlar", data });
  expect(screen.getByText("Faylni administrator yuklaydi.")).toBeInTheDocument();
});

describe("one operator", () => {
  /** The names are already known, so the first thing on the screen is the final one. */
  const open = (at: string, role: User["role"] = "rahbar") =>
    renderApp(
      <Routes>
        <Route path="/operatorlar/:id" element={<OperatorPage />} />
      </Routes>,
      { at, role, data: { "/api/meta": meta } },
    );

  test("the summary, the leads behind it and the speed; the whole list is as long as the summary says", async () => {
    // The address still has the operators chosen on the page before; this page is about Aziza alone
    const asked = serve({ table: ownWork });
    open("/operatorlar/1?period=30d&course_id=3&operator_id=2");
    expect(await screen.findByRole("heading", { level: 1, name: "Aziza" })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: /ta lidga ishlov berildi/ })).toHaveTextContent(/^47 /);

    const all = await screen.findByRole("link", { name: "Hammasi, 47 ta lid" });
    expect(all).toHaveAttribute("href", "/lidlar?period=30d&course_id=3&operator_id=1&by=work");
    const list = within(screen.getByRole("list", { name: "Ishlov berilgan lidlar" }));
    expect(list.getByRole("link")).toHaveAttribute("href", "/lidlar/7?period=30d&course_id=3&operator_id=1&by=work");

    const days = "from=2026-11-23&to=2026-12-22&course_id=3&operator_id=1";
    expect(asked).toEqual(
      expect.arrayContaining([
        `/api/operators?${days}`,
        `/api/operators/daily?${days}`,
        `/api/leads?${days}&by=work&page_size=10`,
      ]),
    );
    expect(asked.join()).not.toContain("operator_id=2");
  });

  test("the speed: in working hours, which are never days, and as long as the person waited", async () => {
    serve({ table: ownWork });
    open("/operatorlar/1");
    const card = (await screen.findByRole("heading", { name: "Javob tezligi" })).closest("section") as HTMLElement;
    const rows = within(card).getAllByRole("row").slice(1);
    expect(rows.map((row) => [...row.children].map((cell) => plain(cell.textContent)))).toEqual([
      ["O'rtacha", "42 daqiqa", "16 soat"],
      ["Yarmi shundan tez", "12 daqiqa", "30 daqiqa"],
      ["10 tadan 9 tasi shundan tez", "28 soat", "20 soat"],
    ]);
  });

  test("the unknown operator has a page like the others; who is not in the reports is explained", async () => {
    const asked = serve({ table: { ...ownWork, rows: [] } });
    const { unmount } = open("/operatorlar/0");
    expect(await screen.findByRole("heading", { level: 1, name: "Noma'lum operator" })).toBeInTheDocument();
    await waitFor(() => expect(asked.join()).toContain("operator_id=0"));
    unmount();

    for (const id of ["99", "aziza"]) {
      const view = open(`/operatorlar/${id}?period=30d`);
      expect(await screen.findByRole("heading", { level: 1, name: "Bunday operator topilmadi" })).toBeInTheDocument();
      expect(screen.getByRole("link", { name: "Hamma operatorlar" })).toHaveAttribute("href", "/operatorlar?period=30d");
      view.unmount();
    }
  });

  test("an operator has no page of unknown work: the API would fill it with the own one", () => {
    const asked = serve({ table: ownWork });
    open("/operatorlar/0?period=30d", "operator");
    expect(screen.getByRole("heading", { level: 1, name: "Bunday operator topilmadi" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Hamma operatorlar" })).toHaveAttribute("href", "/operatorlar?period=30d");
    expect(asked.join()).not.toContain("/api/operators");
  });

  test("an operator finds the own work in the place of everybody's", async () => {
    const asked = serve({ table: ownWork });
    renderApp(<OperatorsPage />, { at: "/operatorlar", role: "operator" });
    expect(await screen.findByRole("heading", { name: /ta lidga ishlov berildi/ })).toHaveTextContent(/^47 /);
    expect(screen.queryByRole("heading", { name: "Kim qancha ishladi" })).not.toBeInTheDocument();
    expect(asked).toContain("/api/operators?from=2026-12-16&to=2026-12-22&operator_id=3");
  });

  test("without any work there are no empty blocks", async () => {
    serve({ table: nothing, leads: leadPage([]) });
    renderApp(<OperatorsPage />, { at: "/operatorlar?period=today", role: "operator" });
    expect(await screen.findByText(/hech narsa yo'q|ma'lumot yo'q/i)).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Javob tezligi" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Ishlov berilgan lidlar" })).not.toBeInTheDocument();
  });
});
