import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { Meta } from "@/api/meta";
import type { Schema } from "@/api/types";
import { addDays, weekday } from "@/lib/dates";
import { renderApp } from "@/test-utils";
import TabelPage from "../TabelPage";
import { monthOptions, readMonth, sheetPath } from "./months";

type Tabel = Schema<"Tabel">;

const NOW = "2026-12-22";

beforeEach(() => vi.setSystemTime(new Date(`${NOW}T04:41:00Z`)));
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const signers = {
  director_title: "Direktor",
  director_name: "N. N. Namunaeva",
  responsible_title: "Mas'ul xodim",
  responsible_name: "",
};

/** A sheet of a month; `hours` by the number of the day. */
function sheet(month: string, students: Record<string, Record<number, number>>, patch: Partial<Tabel> = {}): Tabel {
  const first = `${month}-01`;
  const days = Array.from({ length: 31 }, (_, index) => addDays(first, index)).filter((day) => day.startsWith(month));
  return {
    year: Number(month.slice(0, 4)),
    month: Number(month.slice(5)),
    districts: [],
    days: days.map((day) => ({ day, is_weekend: weekday(day) >= 5 })),
    rows: Object.entries(students).map(([full_name, hours], index) => ({
      id: index + 1,
      full_name,
      hours: days.map((_, position) => hours[position + 1] ?? null),
      total: Object.values(hours).reduce((sum, value) => sum + value, 0),
    })),
    signers,
    ...patch,
  };
}

const november = sheet("2026-11", { "Abdullayev Sanjar": { 2: 4, 3: 0, 4: 2.5 }, "O'rinova Malika": { 30: 0 } });
const december = sheet("2026-12", { "Abdullayev Sanjar": { 1: 4, 21: 4 } });

const meta: Meta = {
  organization: null,
  courses: [],
  districts: [{ id: 11, name: "Yashnobod", region: "Toshkent shahri", is_active: true }],
  sources: [],
  operators: [],
  first_day: "2026-07-01",
  last_day: NOW,
  has_work: true,
  freshness: [{ kind: "attendance", last_import_at: "2026-12-22T04:00:00Z", data_until: null, as_of: null, is_stale: false, limit_days: 7 }],
};

interface Options {
  at?: string;
  role?: "admin" | "rahbar";
  sheets?: Record<string, Tabel>;
  meta?: Meta;
}

/** The page at its own address only, so that a test can leave it and come back. */
const Routed = () => (useLocation().pathname === "/tabel" ? <TabelPage /> : null);

/** Opens the page with a server that knows these sheets; every other month is empty. Returns the calls to it. */
function open({ at = "/tabel", role = "rahbar", sheets = {}, meta: about = meta }: Options = {}) {
  const calls: string[] = [];
  vi.stubGlobal("fetch", (path: string, { method = "GET", body }: RequestInit) => {
    calls.push(method === "GET" ? path : `${method} ${path} ${body as string}`);
    if (method === "POST") return Promise.resolve(Response.json({ detail: { code: "report_empty" } }, { status: 422 }));
    const month = new URLSearchParams(path.split("?")[1]).get("month")?.padStart(2, "0") ?? "";
    return Promise.resolve(Response.json(sheets[path] ?? sheet(`2026-${month}`, {})));
  });
  const { router } = renderApp(<Routed />, { at, role, data: { "/api/meta": about } });
  return { calls, router };
}

const month = () => screen.getByRole("combobox", { name: "Oy" });
const cellsOf = (name: string) =>
  within(screen.getByRole("row", { name: new RegExp(name) })).getAllByRole("cell").map((cell) => cell.textContent);

test("the days of a weekend are grey from the head to the last row", async () => {
  open({ at: "/tabel?month=2026-11", sheets: { [sheetPath("2026-11", [])]: november } });
  const table = await screen.findByRole("table");
  // 1 November 2026 is a Sunday; the first two columns are the number and the name.
  const heads = within(table).getAllByRole("columnheader");
  const cells = within(within(table).getByRole("row", { name: /Abdullayev/ })).getAllByRole("cell");
  const [sunday, monday] = ["1", "2"].map((day) => heads.findIndex((head) => head.textContent === day));
  expect(heads[sunday ?? 0]).toHaveClass("bg-ground");
  expect(heads[monday ?? 0]).toHaveClass("bg-sheet");
  // The name is the head of its row, so the cells of the row are one place behind.
  expect(cells[(sunday ?? 0) - 1]).toHaveClass("bg-ground");
  expect(cells[(monday ?? 0) - 1]).toHaveClass("bg-sheet");
  expect(cells[(monday ?? 0) - 1]).toHaveTextContent("4");
});

describe("the month", () => {
  test("begins with the latest one that has any attendance", async () => {
    const { calls } = open({ sheets: { [sheetPath("2026-11", [])]: november } });
    expect(await screen.findByRole("heading", { name: "2 ta o'quvchi" })).toBeInTheDocument();
    expect(month()).toHaveDisplayValue("Noyabr");
    expect(calls).toEqual([sheetPath("2026-12", []), sheetPath("2026-11", [])]);
  });

  test("is this one when nothing was ever imported, and then the page says which file is needed", async () => {
    const freshness = [{ kind: "attendance" as const, last_import_at: null, data_until: null, as_of: null, is_stale: true, limit_days: 7 }];
    open({ meta: { ...meta, freshness } });
    expect(await screen.findByText("Davomat yuklanmagan")).toBeInTheDocument();
    expect(month()).toHaveDisplayValue("Dekabr");
  });

  test("lives in the address, so the arrows and a link lead to the same sheet", async () => {
    const { router, calls } = open({ at: "/tabel?month=2026-11", sheets: { [sheetPath("2026-11", [])]: november } });
    expect(await screen.findByRole("heading", { name: "2 ta o'quvchi" })).toBeInTheDocument();
    expect(calls).toEqual([sheetPath("2026-11", [])]);
    await userEvent.click(screen.getByRole("button", { name: "Oy: oldingisi" }));
    expect(router.state.location.search).toBe("?month=2026-10");
    expect(await screen.findByRole("heading", { name: "Oktabr: davomat yo'q" })).toBeInTheDocument();
  });

  test("that is loading is neither called empty nor given the students of the one before", async () => {
    open({ at: "/tabel?month=2026-11", sheets: { [sheetPath("2026-11", [])]: november } });
    expect(await screen.findByRole("region", { name: "Davomat tabeli, Noyabr" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Oy: oldingisi" }));
    expect(await screen.findByRole("heading", { name: "Oktabr: davomat yo'q" })).toBeInTheDocument();

    vi.stubGlobal("fetch", () => new Promise(() => undefined));
    await userEvent.click(screen.getByRole("button", { name: "Oy: oldingisi" }));
    expect(month()).toHaveDisplayValue("Sentabr");
    expect(screen.queryByText(/davomat yo'q/)).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Yuklanmoqda");
  });

  test("is ignored when it has not begun or does not exist", () => {
    const read = (text: string) => readMonth(new URLSearchParams({ month: text }), NOW);
    expect(["2026-12", "2026-01", "2027-01", "2026-13", "1999-12", "dekabr", ""].map(read)).toEqual([
      "2026-12",
      "2026-01",
      null,
      null,
      null,
      null,
      null,
    ]);
  });

  test("can be one of the last twelve, or an older one from a saved link", () => {
    const labels = monthOptions(NOW, null).map(({ label }) => label);
    expect([labels.length, labels[0], labels.at(-1)]).toEqual([12, "Dekabr", "Yanvar"]);
    expect(monthOptions("2027-01-05", "2025-11").map(({ label }) => label).slice(0, 2)).toEqual(["Yanvar", "2026-yil dekabr"]);
    expect(monthOptions("2027-01-05", "2025-11").at(-1)).toEqual({ value: "2025-11", label: "2025-yil noyabr" });
  });
});

describe("the sheet", () => {
  test("is the paper: hours, 0 for an absence, nothing where there was no lesson, the total at the end", async () => {
    open({ at: "/tabel?month=2026-11", sheets: { [sheetPath("2026-11", [])]: november } });
    const region = await screen.findByRole("region", { name: "Davomat tabeli, Noyabr" });
    const headers = within(region).getAllByRole("columnheader").map((header) => header.textContent);
    expect(headers).toEqual(["T/R", "F.I.Sh.", ...Array.from({ length: 30 }, (_, index) => String(index + 1)), "JAMI"]);
    expect(cellsOf("Abdullayev Sanjar")).toEqual(["1", "", "4", "0", "2,5", ...Array<string>(26).fill(""), "6,5"]);
    // Absent all month long is still a line of the sheet
    expect(cellsOf("O'rinova Malika").slice(-2)).toEqual(["0", "0"]);
  });

  test("marks the days off", async () => {
    open({ at: "/tabel?month=2026-11", sheets: { [sheetPath("2026-11", [])]: november } });
    await screen.findByRole("region", { name: "Davomat tabeli, Noyabr" });
    const isGrey = (day: string) => screen.getByRole("columnheader", { name: day }).className.includes("bg-ground");
    // 1 November 2026 is a Sunday
    expect(["1", "2", "6", "7", "8", "9"].filter(isGrey)).toEqual(["1", "7", "8"]);
  });

  test("of a month that still goes on says how far it is filled in", async () => {
    open({ at: "/tabel?month=2026-12", sheets: { [sheetPath("2026-12", [])]: december } });
    expect(await screen.findByText("21-dekabr holati")).toBeInTheDocument();
  });
});

describe("who signs", () => {
  const at = "/tabel?month=2026-11";
  const sheets = { [sheetPath("2026-11", [])]: november };

  test("a missing name is pointed out, and an administrator can go and write it", async () => {
    open({ at, sheets, role: "admin" });
    expect(await screen.findByText("N. N. Namunaeva")).toBeInTheDocument();
    expect(screen.getByText("ismi yozilmagan")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Sozlamalarda yozish" })).toHaveAttribute("href", "/sozlamalar/tabel");
  });

  test("a name written there is on the sheet when the administrator comes back", async () => {
    const stored = { ...sheets };
    const { router } = open({ at, sheets: stored, role: "admin" });
    await userEvent.click(await screen.findByRole("link", { name: "Sozlamalarda yozish" }));
    expect(screen.queryByRole("region")).not.toBeInTheDocument();

    vi.setSystemTime(Date.now() + 15_000);
    stored[sheetPath("2026-11", [])] = { ...november, signers: { ...signers, responsible_name: "A. A. Aliyev" } };
    await act(() => router.navigate(-1));
    expect(await screen.findByText("A. A. Aliyev")).toBeInTheDocument();
    expect(screen.queryByText("ismi yozilmagan")).not.toBeInTheDocument();
  });

  test("others see the hint without a link to a closed page", async () => {
    open({ at, sheets });
    expect(await screen.findByText("ismi yozilmagan")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Sozlamalarda yozish" })).not.toBeInTheDocument();
  });

  test("with both names there is nothing to point out", async () => {
    const complete = { ...november, signers: { ...signers, responsible_name: "A. A. Aliyev" } };
    open({ at, sheets: { [sheetPath("2026-11", [])]: complete } });
    expect(await screen.findByText("A. A. Aliyev")).toBeInTheDocument();
    expect(screen.queryByText("ismi yozilmagan")).not.toBeInTheDocument();
  });
});

test("the Word file is made for the month and the districts on the screen", async () => {
  const path = sheetPath("2026-11", [0, 11]);
  const { calls } = open({ at: "/tabel?month=2026-11&district_id=11&district_id=0&course_id=3", sheets: { [path]: november } });
  await userEvent.click(await screen.findByRole("button", { name: "Word yuklab olish" }));
  expect(calls).toEqual([path, 'POST /api/reports {"kind":"tabel_docx","year":2026,"month":11,"district_id":[0,11]}']);
});

describe("a month without attendance", () => {
  test("offers all districts when only the chosen one has none", async () => {
    const { router } = open({
      at: "/tabel?month=2026-11&district_id=11",
      sheets: { [sheetPath("2026-11", [])]: november },
    });
    expect(await screen.findByRole("heading", { name: "Noyabr: tanlangan tumanda davomat yo'q" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Hamma tumanlarni ko'rsatish" }));
    expect(await screen.findByRole("heading", { name: "2 ta o'quvchi" })).toBeInTheDocument();
    expect(router.state.location.search).toBe("?month=2026-11");
  });

  test("leads to the import only those who may use it", async () => {
    open({ at: "/tabel?month=2026-05", role: "admin" });
    expect(await screen.findByRole("link", { name: "Import sahifasini ochish" })).toHaveAttribute("href", "/import");
  });

  test("tells the others to take another month", async () => {
    open({ at: "/tabel?month=2026-05" });
    expect(await screen.findByText(/Boshqa oyni tanlab ko'ring\.$/)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Import sahifasini ochish" })).not.toBeInTheDocument();
  });
});

test("a failed question can be asked again", async () => {
  const fail = vi.fn(() => Promise.resolve(Response.json({ detail: { code: "forbidden" } }, { status: 403 })));
  vi.stubGlobal("fetch", fail);
  renderApp(<TabelPage />, { at: "/tabel", data: { "/api/meta": meta } });
  expect(await screen.findByRole("alert")).toHaveTextContent("Bu amal uchun ruxsatingiz yo'q.");
  await userEvent.click(screen.getByRole("button", { name: "Qayta urinish" }));
  await waitFor(() => expect(fail).toHaveBeenCalledTimes(2));
});
