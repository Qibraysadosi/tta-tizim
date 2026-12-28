import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { Meta } from "@/api/meta";
import type { Report, ReportPage } from "@/api/reports";
import { Toaster } from "@/components/ui/Toaster";
import { dismissToast, getToasts } from "@/lib/toast";
import { renderApp } from "@/test-utils";
import ReportsPage from "../ReportsPage";
import { choicesFor, type NewKind, usualChoice } from "./choices";
import { describeReport } from "./describe";

const NOW = "2026-12-22";

const meta: Meta = {
  organization: null,
  courses: [],
  districts: [{ id: 11, name: "Yashnobod", region: "Toshkent shahri", is_active: true }],
  sources: [],
  operators: [],
  first_day: "2026-07-01",
  last_day: NOW,
  has_work: true,
  freshness: [],
};

const daily: Report = {
  id: 12,
  kind: "daily_pdf",
  file_name: "Kunlik xulosa 21.12.2026.pdf",
  file_size: 21_967,
  first_day: "2026-12-21",
  last_day: "2026-12-21",
  params: { day: "2026-12-21" },
  created_at: "2026-12-22T04:41:00Z",
  created_by: { id: 1, full_name: "Namunaev Botir" },
};
const weekly: Report = {
  ...daily,
  id: 11,
  kind: "weekly_xlsx",
  file_name: "Haftalik hisobot 14.12.2026-20.12.2026.xlsx",
  first_day: "2026-12-14",
  last_day: "2026-12-20",
  params: { from: "2026-12-14", to: "2026-12-20" },
  created_at: "2026-12-21T13:05:00Z",
  created_by: null,
};

/** The server: the documents it has, the calls it got. */
let shelf: Report[];
let calls: [call: string, body: unknown][];

beforeEach(() => {
  vi.setSystemTime(new Date(`${NOW}T04:41:00Z`));
  [shelf, calls] = [[daily, weekly], []];
  vi.stubGlobal("fetch", (path: string, { method = "GET", body }: RequestInit) => {
    calls.push([`${method} ${path}`, body ? JSON.parse(body as string) : null]);
    if (method === "POST") return Promise.resolve(Response.json(daily, { status: 201 }));
    if (path.endsWith("/file")) return Promise.resolve(new Response("%PDF-1.4"));
    const id = Number(path.split("/").at(-1));
    if (method === "DELETE") {
      shelf = shelf.filter((report) => report.id !== id);
      return Promise.resolve(new Response(null, { status: 204 }));
    }
    const params = new URLSearchParams(path.split("?")[1]);
    const [page, size] = [Number(params.get("page")), Number(params.get("page_size"))];
    const answer: ReportPage = {
      items: shelf.slice((page - 1) * size, page * size),
      total: shelf.length,
      page,
      page_size: size,
    };
    return Promise.resolve(Response.json(answer));
  });
  URL.createObjectURL = () => "blob:report";
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  for (const { id } of getToasts()) dismissToast(id);
});

interface Options {
  role?: "admin" | "rahbar";
  at?: string;
  about?: Meta;
}

function open({ role = "rahbar", at = "/hisobotlar", about = meta }: Options = {}) {
  const page = (
    <>
      <ReportsPage />
      <Toaster />
    </>
  );
  return renderApp(page, { at, role, data: { "/api/meta": about } });
}

const history = () => screen.findByRole("list", { name: "Oldingi hisobotlar" });

describe("the choice", () => {
  const offered = (kind: NewKind, now = NOW, firstDay = "2026-12-01") => choicesFor(kind, now, firstDay);
  const usual = (kind: NewKind, lastDay = NOW, now = NOW) => usualChoice(offered(kind, now, "2026-07-01"), lastDay)?.from;

  test("reaches back to the first day with data", () => {
    expect(offered("daily_pdf").length).toBe(22);
    expect(offered("weekly_xlsx").map(({ label }) => label)).toEqual([
      "Shu hafta",
      "O'tgan hafta",
      "7–13-dekabr",
      "30-noyabr – 6-dekabr",
    ]);
    expect(offered("monthly_xlsx").map(({ label, note }) => [label, note])).toEqual([["Shu oy", "1–22-dekabr"]]);
  });

  test("is at first the newest one that is over: yesterday, last week, last month", () => {
    expect([usual("daily_pdf"), usual("weekly_xlsx"), usual("monthly_xlsx")]).toEqual(["2026-12-21", "2026-12-14", "2026-11-01"]);
  });

  test("goes back to where the data ends, because a report about empty days is empty", () => {
    expect([usual("daily_pdf", "2026-12-18"), usual("weekly_xlsx", "2026-12-11"), usual("monthly_xlsx", "2026-10-31")]).toEqual([
      "2026-12-18",
      "2026-12-07",
      "2026-10-01",
    ]);
  });

  test("is the one that still goes on when there is no other", () => {
    expect(usualChoice(offered("daily_pdf", NOW, NOW), NOW)?.label).toBe("Bugun");
  });
});

describe("one tap", () => {
  test("on every button makes the usual document", async () => {
    open();
    await userEvent.click(screen.getByRole("button", { name: "PDF yuklab olish: Kunlik xulosa" }));
    await userEvent.click(screen.getByRole("button", { name: "Excel yuklab olish: Haftalik hisobot" }));
    await userEvent.click(screen.getByRole("button", { name: "Excel yuklab olish: Oylik hisobot" }));
    await waitFor(() => expect(calls.filter(([call]) => call === "GET /api/reports/12/file")).toHaveLength(3));
    expect(calls.filter(([call]) => call.startsWith("POST")).map(([, body]) => body)).toEqual([
      { kind: "daily_pdf", day: "2026-12-21" },
      { kind: "weekly_xlsx", from: "2026-12-14", to: "2026-12-20" },
      { kind: "monthly_xlsx", from: "2026-11-01", to: "2026-11-30" },
    ]);
    expect((await screen.findAllByText("Yuklab olindi: Kunlik xulosa 21.12.2026.pdf")).length).toBeGreaterThan(0);
  });

  test("after another choice makes that one; a week that goes on ends today", async () => {
    open();
    await userEvent.click(screen.getByRole("button", { name: "Hafta: keyingisi" }));
    await userEvent.click(screen.getByRole("button", { name: "Excel yuklab olish: Haftalik hisobot" }));
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Kun" }), "20-dekabr, yakshanba");
    await userEvent.click(screen.getByRole("button", { name: "PDF yuklab olish: Kunlik xulosa" }));
    await waitFor(() =>
      expect(calls.filter(([call]) => call.startsWith("POST")).map(([, body]) => body)).toEqual([
        { kind: "weekly_xlsx", from: "2026-12-21", to: "2026-12-22" },
        { kind: "daily_pdf", day: "2026-12-20" },
      ]),
    );
  });

  test("is not offered while there is no data at all", () => {
    open({ about: { ...meta, first_day: null, last_day: null } });
    expect(screen.getByRole("heading", { name: "Hali lid yo'q" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /yuklab olish/ })).not.toBeInTheDocument();
  });
});

test("a document is described by what it is about, not by its file name", () => {
  const about = (patch: Partial<Report>) => describeReport({ ...daily, ...patch }, meta, NOW);
  const month = { kind: "tabel_docx", first_day: "2026-11-01", last_day: "2026-11-30" } as const;
  expect(about({})).toBe("21-dekabr, dushanba");
  expect(about(weekly)).toBe("14–20-dekabr");
  expect(about({ ...weekly, params: { ...weekly.params, course_id: [3] } })).toBe("14–20-dekabr, filtr bilan");
  expect(about({ ...weekly, kind: "leads_xlsx" })).toBe("14–20-dekabr");
  expect(about({ ...weekly, kind: "leads_xlsx", params: { ...weekly.params, neglected: true } })).toBe("14–20-dekabr, filtr bilan");
  expect(about({ kind: "matching_xlsx", first_day: null, last_day: null, params: { subject: "sheet" } })).toBe("Kursga yozilganlar jadvali");
  expect(about({ kind: "matching_xlsx", first_day: null, last_day: null, params: { subject: "sheet", q: "ali" } })).toBe(
    "Kursga yozilganlar jadvali, filtr bilan",
  );
  expect(about({ ...month, params: { year: 2026, month: 11 } })).toBe("Noyabr, barcha tumanlar");
  expect(about({ ...month, params: { district_id: [11] } })).toBe("Noyabr, Yashnobod");
  expect(about({ ...month, params: { district_id: [0] } })).toBe("Noyabr, tumani tanilmaganlar");
  expect(about({ ...month, params: { district_id: [0, 11, 12] } })).toBe("Noyabr, 3 ta tuman");
  // A district that was removed from the dictionary meanwhile
  expect(about({ ...month, params: { district_id: [99] } })).toBe("Noyabr, 1 ta tuman");
});

describe("earlier reports", () => {
  test("say what, when, who and how large; an author who has left takes no room", async () => {
    open();
    const items = within(await history()).getAllByRole("listitem").map((item) => item.textContent.replaceAll("\u00a0", " "));
    expect(items).toEqual([
      "Kunlik xulosa21-dekabr, dushanba21 KBBugun 09:41Namunaev Botir",
      "Haftalik hisobot14–20-dekabr21 KBKecha 18:05",
    ]);
  });

  test("can be downloaded again without making them anew", async () => {
    open();
    await userEvent.click(await screen.findByRole("button", { name: `Yuklab olish: ${weekly.file_name}` }));
    await waitFor(() => expect(calls.at(-1)?.[0]).toBe("GET /api/reports/11/file"));
    expect(calls.some(([call]) => call.startsWith("POST"))).toBe(false);
  });

  test("are deleted by an administrator only, after a question that names the file", async () => {
    const { unmount } = open();
    await history();
    expect(screen.queryByRole("button", { name: /^O'chirish/ })).not.toBeInTheDocument();
    unmount();

    open({ role: "admin" });
    await userEvent.click(await screen.findByRole("button", { name: `O'chirish: ${daily.file_name}` }));
    const question = screen.getByRole("dialog", { name: "Hisobot o'chirilsinmi?" });
    expect(question).toHaveTextContent("«Kunlik xulosa 21.12.2026.pdf» fayli serverdan butunlay o'chadi.");
    await userEvent.click(within(question).getByRole("button", { name: "Bekor qilish" }));
    expect(calls.some(([call]) => call.startsWith("DELETE"))).toBe(false);

    await userEvent.click(screen.getByRole("button", { name: `O'chirish: ${daily.file_name}` }));
    await userEvent.click(within(question).getByRole("button", { name: "O'chirish" }));
    await waitFor(async () => expect(within(await history()).getAllByRole("listitem")).toHaveLength(1));
    expect(screen.queryByRole("dialog", { name: "Hisobot o'chirilsinmi?" })).not.toBeInTheDocument();
    expect(calls.filter(([call]) => call.startsWith("DELETE")).map(([call]) => call)).toEqual(["DELETE /api/reports/12"]);
  });

  test("come in pages; without the last one of a page the page before is shown", async () => {
    shelf = Array.from({ length: 11 }, (_, index) => ({ ...daily, id: 30 - index }));
    const { router } = open({ role: "admin", at: "/hisobotlar?page=2" });
    expect(within(await history()).getAllByRole("listitem")).toHaveLength(1);
    await userEvent.click(screen.getByRole("button", { name: /^O'chirish/ }));
    await userEvent.click(within(screen.getByRole("dialog", { name: "Hisobot o'chirilsinmi?" })).getByRole("button", { name: "O'chirish" }));
    await waitFor(() => expect(router.state.location.search).toBe("?page=1"));
    expect(within(await history()).getAllByRole("listitem")).toHaveLength(10);
  });

  test("are announced as empty before the first one", async () => {
    shelf = [];
    open();
    expect(await screen.findByText("Hali birorta hisobot tuzilmagan.")).toBeInTheDocument();
  });
});
