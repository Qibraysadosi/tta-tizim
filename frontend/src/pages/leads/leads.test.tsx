import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { User } from "@/api/auth";
import type { Schema } from "@/api/types";
import { renderApp, showWideLayout } from "@/test-utils";
import LeadsPage from "../LeadsPage";
import { describeEntry, describeEvent, describeFirstResponse, describeWaiting, groupEvents } from "./describe";
import LeadPage from "./LeadPage";
import { detail, event, lead, leadPage, meta, neglected, NOW } from "./sample";
import { chipParams, readSearch, searchOrder } from "./search";

beforeEach(() => vi.setSystemTime(NOW));
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const plain = (text: string | null | undefined) => (text ?? "").replaceAll("\u00a0", " ");

describe("the search in the address", () => {
  const read = (search: string) => readSearch(new URLSearchParams(search));

  test("is read as it was written; anything unusable is ignored", () => {
    expect(read("q= ali &status=none&status=keladi&duplicates=true&by=work&page=4")).toEqual({
      text: "ali",
      chips: ["keladi", "none", "duplicates"],
      isByWork: true,
      page: 4,
    });
    expect(read("status=yangi&neglected=false&by=arrival&page=-2")).toEqual({
      text: "",
      chips: [],
      isByWork: false,
      page: 1,
    });
    expect(read(`q=${"a".repeat(300)}`).text).toHaveLength(100);
  });

  test("statuses share a name, the other lists have one each", () => {
    expect(chipParams(["keladi", "none", "neglected"])).toEqual({
      status: ["keladi", "none"],
      neglected: "true",
      duplicates: null,
      unrecognized: null,
    });
  });

  test("is ordered as a document in the words of the API", () => {
    expect(searchOrder(read("status=none&status=keladi&duplicates=true&by=work&q=ali&page=4"))).toEqual({
      status: ["keladi", "none"],
      neglected: null,
      duplicates: true,
      unrecognized: false,
      by: "work",
      q: "ali",
    });
  });
});

describe("words", () => {
  test("waiting is counted in whole working hours", () => {
    expect(describeWaiting(19_800)).toBe("5 ish soati javobsiz");
    expect(plain(describeWaiting(2_700))).toBe("45 daqiqa javobsiz");
  });

  test("what was not recognised is quoted, what was not written is missing", () => {
    expect(describeEntry({ id: 3, name: "Massaj" }, "massaj kursi")).toBe("Massaj");
    expect(describeEntry(null, "ingliz tili")).toBe("«ingliz tili», tanilmagan");
    expect(describeEntry(null, null)).toBeNull();
  });

  test("the first answer tells how much of the time the call centre was open", () => {
    expect(plain(describeFirstResponse(detail()))).toBe(
      "Birinchi javob 16 soat 7 daqiqa ichida berilgan, shundan ish vaqti 1 soat 7 daqiqa.",
    );
    expect(plain(describeFirstResponse(detail({ first_response_sec: 540, first_response_work_sec: 540 })))).toBe(
      "Birinchi javob 9 daqiqa ichida berilgan.",
    );
    expect(describeFirstResponse(detail({ first_response_sec: null }))).toBeNull();
  });

  test.each<[string, Partial<Schema<"LeadEventOut">>, string]>([
    ["a usual one", {}, "Aziza, bugun 09:12"],
    ["an operator guessed from a comment", { is_operator_inferred: true }, "Aziza, izohiga qarab aniqlangan, bugun 09:12"],
    ["a time that nobody knows", { is_time_estimated: true }, "Aziza, aniq vaqti noma'lum"],
    ["somebody who is no operator", { operator: null, author: "Botir N." }, "Botir N., bugun 09:12"],
    ["nobody at all", { operator: null }, "kimligi noma'lum, bugun 09:12"],
    [
      "a reaction that was taken off",
      { removed_at: "2026-12-22T04:20:00Z" },
      "Aziza, bugun 09:12, olib tashlangan: bugun 09:20",
    ],
    ["work that no report counts", { is_counted: false }, "Aziza, bugun 09:12, hisobotda sanalmaydi"],
  ])("who and when: %s", (_, change, text) => {
    expect(describeEvent(event(change))).toBe(text);
  });

  test("a reaction and its comment are one step, the next call is another", () => {
    const events = [
      event({ id: 1 }),
      event({ id: 2, kind: "comment", text: "ertaga keladi" }),
      event({ id: 3, at: "2026-12-22T04:30:00Z", status: "kotarmadi" }),
    ];
    expect(groupEvents(events).map(({ meta, events: together }) => [meta, together.map(({ id }) => id)])).toEqual([
      ["Aziza, bugun 09:12", [1, 2]],
      ["Aziza, bugun 09:30", [3]],
    ]);
  });
});

/** Answers every list of leads with the same page and remembers what was asked. */
function serveLeads(answer: Schema<"LeadPage">, about: Partial<Schema<"Meta">> = {}): string[] {
  const asked: string[] = [];
  vi.stubGlobal("fetch", (path: string) => {
    if (path === "/api/meta") return Promise.resolve(Response.json({ ...meta, ...about }));
    asked.push(path.slice("/api/leads?".length));
    return Promise.resolve(Response.json(answer));
  });
  return asked;
}

describe("the list", () => {
  const rows = () => within(screen.getByRole("list", { name: "Lidlar" })).getAllByRole("listitem");

  test("on a phone shows name, result, course and time, and opens the lead with the same address", async () => {
    serveLeads(leadPage([lead({ is_duplicate: true }), neglected], 317));
    renderApp(<LeadsPage />, { at: "/lidlar?period=30d&page=2" });
    expect(await screen.findByText("317 ta lid")).toBeInTheDocument();
    expect(rows().map((row) => row.textContent)).toEqual([
      "Karimova Nilufar takrorKeladiMassajKecha 17:05Chilonzor, Aziza",
      "Tursunov Aziz5 ish soati javobsizMassajKecha 17:05Chilonzor",
    ]);
    expect(within(rows()[0] as HTMLElement).getByRole("link")).toHaveAttribute("href", "/lidlar/7?period=30d&page=2");
  });

  test("on a computer has a column for everything else", async () => {
    showWideLayout();
    serveLeads(leadPage([lead({ district: null, raw_district: "uyim yaqinida" })]));
    renderApp(<LeadsPage />, { at: "/lidlar" });
    await screen.findByText("1 ta lid");
    const cells = within(screen.getByRole("table")).getAllByRole("cell");
    expect(cells.map((cell) => plain(cell.textContent))).toEqual([
      "Karimova Nilufar",
      "Keladi",
      "Massaj",
      "«uyim yaqinida», tanilmagan",
      "+998 00 123 45 67",
      "Aziza",
      "Kecha 17:05",
    ]);
  });

  test("a link typed as a course may break anywhere, a known course only between words", async () => {
    showWideLayout();
    const link = `https://t.me/${"a".repeat(400)}`;
    serveLeads(leadPage([lead(), lead({ id: 8, course: null, raw_course: link })], 2));
    renderApp(<LeadsPage />, { at: "/lidlar" });
    expect(await screen.findByText(`«${link}», tanilmagan`)).toHaveClass("[overflow-wrap:anywhere]");
    expect(screen.getByText("Massaj")).not.toHaveClass("[overflow-wrap:anywhere]");
  });

  test("a tablet shows what it has room for; neglected leads have no operator to show", async () => {
    vi.spyOn(window, "matchMedia").mockImplementation(
      (query) => Object.assign(new EventTarget(), { matches: query === "(min-width: 1024px)" }) as unknown as MediaQueryList,
    );
    serveLeads(leadPage([lead()]));
    const headers = async (at: string) => {
      const { unmount } = renderApp(<LeadsPage />, { at });
      await screen.findByText("1 ta lid");
      const texts = screen.getAllByRole("columnheader").map((header) => header.textContent);
      unmount();
      return texts;
    };
    expect(await headers("/lidlar")).toEqual(["Ism", "Holat", "Kurs", "Operator", "Kelgan vaqti"]);
    expect(await headers("/lidlar?q=1234567")).toEqual(["Ism", "Holat", "Telefon", "Kelgan vaqti"]);
    expect(await headers("/lidlar?neglected=true")).toEqual(["Ism", "Holat", "Kurs", "Kelgan vaqti"]);
    showWideLayout();
    expect(await headers("/lidlar?neglected=true")).toEqual(["Ism", "Holat", "Kurs", "Tuman", "Telefon", "Kelgan vaqti"]);
  });

  test("a chip asks the server at once, starts from the first page and can be taken back", async () => {
    const asked = serveLeads(leadPage([lead()]));
    const { router } = renderApp(<LeadsPage />, { at: "/lidlar?course_id=3&page=4" });
    await screen.findByText("1 ta lid");
    expect(asked).toEqual(["from=2026-12-16&to=2026-12-22&course_id=3&page=4&page_size=30"]);

    await userEvent.click(screen.getByRole("button", { name: "Holatsiz" }));
    await userEvent.click(screen.getByRole("button", { name: "Takroriy" }));
    expect(router.state.location.search).toBe("?course_id=3&status=none&duplicates=true");
    expect(asked.at(-1)).toBe(
      "from=2026-12-16&to=2026-12-22&course_id=3&status=none&duplicates=true&page=1&page_size=30",
    );
    expect(screen.getByRole("button", { name: "Holatsiz" })).toHaveAttribute("aria-pressed", "true");

    await userEvent.click(screen.getByRole("button", { name: "Holatsiz" }));
    expect(router.state.location.search).toBe("?course_id=3&duplicates=true");
  });

  test("a search goes to the address; after a search by number a phone shows the numbers", async () => {
    const asked = serveLeads(leadPage([lead()]));
    const { router } = renderApp(<LeadsPage />, { at: "/lidlar" });
    await screen.findByText("1 ta lid");
    expect(screen.queryByText(/123 45 67/)).not.toBeInTheDocument();

    const field = screen.getByRole("searchbox", { name: "Ism yoki telefon" });
    fireEvent.change(field, { target: { value: " 1234567 " } });
    fireEvent.keyDown(field, { key: "Enter" });
    expect(router.state.location.search).toBe("?q=1234567");
    expect(await screen.findByText(/123.45.67/)).toBeInTheDocument();
    expect(asked.at(-1)).toContain("q=1234567");
  });

  test("the list of an operator's work is as long as the table of operators says, and says what the days mean", async () => {
    const asked = serveLeads(leadPage([lead()], 47));
    renderApp(<LeadsPage />, { at: "/lidlar?by=work&operator_id=1" });
    await screen.findByText("47 ta lid");
    expect(asked[0]).toBe("from=2026-12-16&to=2026-12-22&operator_id=1&by=work&page=1&page_size=30");
    const basis = screen.getByRole("combobox", { name: "Davr nimaga tegishli" });
    expect(basis).toHaveDisplayValue("Ishlangan kuni bo'yicha");
    await userEvent.selectOptions(basis, "Kelgan kuni bo'yicha");
    expect(asked.at(-1)).not.toContain("by=work");
  });

  test("an operator is not offered lists that are empty by definition", async () => {
    serveLeads(leadPage([lead()]));
    renderApp(<LeadsPage />, { role: "operator" });
    await screen.findByText("1 ta lid");
    const chips = within(screen.getByRole("group", { name: "Tezkor filtrlar" })).getAllByRole("button");
    expect(chips.map((chip) => chip.textContent)).toEqual([
      "Keladi",
      "O'ylayapti",
      "Ko'tarmadi",
      "Rad etdi",
      "Raqam yo'q",
      "Holatsiz",
      "Takroriy",
    ]);
  });

  test("an operator who opens the manager's link to the neglected leads is not told that there are none", async () => {
    serveLeads(leadPage([]));
    renderApp(<LeadsPage />, { at: "/lidlar?neglected=true", role: "operator" });
    expect(await screen.findByRole("heading", { name: "Bu ro'yxat operatorlarga ko'rinmaydi" })).toBeInTheDocument();
    expect(screen.queryByText("Qarovsiz lid yo'q")).not.toBeInTheDocument();
  });

  test("neglected leads carry the moment they are counted at; none of them is good news", async () => {
    serveLeads(leadPage([neglected]));
    const { unmount } = renderApp(<LeadsPage />, { at: "/lidlar?neglected=true" });
    expect(await screen.findByText("bugun 09:30 holatiga ko'ra")).toBeInTheDocument();
    unmount();

    serveLeads(leadPage([]));
    renderApp(<LeadsPage />, { at: "/lidlar?neglected=true" });
    expect(await screen.findByRole("heading", { name: "Qarovsiz lid yo'q" })).toBeInTheDocument();
  });

  test("leads whose answers are not loaded yet are not called neglected: the page says up to when it knows them", async () => {
    const until = { as_of: "2026-12-21T12:30:00Z", unknown: 12 };
    const warning = "12 ta lidga javob berilgani noma'lum: muhokama guruhi tarixi kecha 17:30 gacha yuklangan.";
    serveLeads({ ...leadPage([neglected]), ...until });
    const { unmount } = renderApp(<LeadsPage />, { at: "/lidlar?neglected=true", role: "admin" });
    expect(await screen.findByText(warning)).toBeInTheDocument();
    expect(screen.getByText("kecha 17:30 holatiga ko'ra")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Import" })).toHaveAttribute("href", "/import");
    unmount();

    serveLeads({ ...leadPage([]), ...until });
    renderApp(<LeadsPage />, { at: "/lidlar?neglected=true" });
    expect(await screen.findByRole("heading", { name: "Qaysi lid qarovsizligi hali noma'lum" })).toBeInTheDocument();
    expect(screen.getByText(warning)).toBeInTheDocument();
    expect(screen.queryByText("Qarovsiz lid yo'q")).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Import" })).not.toBeInTheDocument(); // closed to a rahbar
  });

  test("before the work of the operators is loaded, nobody can tell who was neglected", async () => {
    serveLeads(leadPage([]), { has_work: false });
    renderApp(<LeadsPage />, { at: "/lidlar?neglected=true", role: "admin" });
    expect(await screen.findByRole("heading", { name: "Operatorlar ishi hali yuklanmagan" })).toBeInTheDocument();
    expect(screen.getByText(/^Reaksiya va izohlar kanalga ulangan muhokama guruhida turadi\./)).toBeInTheDocument();
    expect(screen.queryByText("Qarovsiz lid yo'q")).not.toBeInTheDocument();
  });

  test("when nothing is found, one tap clears the search and all filters but the period", async () => {
    serveLeads(leadPage([]));
    const { router } = renderApp(<LeadsPage />, { at: "/lidlar?period=30d&course_id=3&q=zzz&status=keladi" });
    expect(await screen.findByRole("heading", { name: "Bu filtr bo'yicha hech narsa yo'q" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Filtrlarni tozalash" }));
    expect(router.state.location.search).toBe("?period=30d");
    expect(screen.getByRole("searchbox")).toHaveValue("");
  });

  test("the Excel file is ordered with everything that the screen is narrowed by", async () => {
    const calls: [string, unknown][] = [];
    vi.stubGlobal("fetch", (address: string, init: RequestInit) => {
      if (address === "/api/meta") return Promise.resolve(Response.json(meta));
      if (address.startsWith("/api/leads")) return Promise.resolve(Response.json(leadPage([neglected], 317)));
      calls.push([`${init.method ?? "GET"} ${address}`, init.body ? JSON.parse(init.body as string) : null]);
      return Promise.resolve(
        address === "/api/reports"
          ? Response.json({ id: 12, file_name: "Qarovsiz lidlar.xlsx" }, { status: 201 })
          : new Response("xlsx"),
      );
    });
    URL.createObjectURL = () => "blob:report";
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);

    renderApp(<LeadsPage />, { at: "/lidlar?period=30d&district_id=2&neglected=true&q=ali&page=2" });
    await screen.findByText("317 ta lid");
    await userEvent.click(screen.getByRole("button", { name: "Excel" }));
    await waitFor(() => expect(calls.map(([call]) => call)).toEqual(["POST /api/reports", "GET /api/reports/12/file"]));
    expect(calls[0]?.[1]).toEqual({
      kind: "leads_xlsx",
      from: "2026-11-23",
      to: "2026-12-22",
      course_id: [],
      district_id: [2],
      source_id: [],
      operator_id: [],
      status: [],
      neglected: true,
      duplicates: null,
      unrecognized: false,
      by: "arrival",
      q: "ali",
    });
  });

  test("an operator has no Excel button, and an empty list has nothing to save", async () => {
    serveLeads(leadPage([lead()]));
    const { unmount } = renderApp(<LeadsPage />, { role: "operator" });
    await screen.findByText("1 ta lid");
    expect(screen.queryByRole("button", { name: "Excel" })).not.toBeInTheDocument();
    unmount();

    serveLeads(leadPage([]));
    renderApp(<LeadsPage />, { at: "/lidlar?q=zzz" });
    await screen.findByRole("heading", { name: "Bu filtr bo'yicha hech narsa yo'q" });
    expect(screen.getByRole("button", { name: "Excel" })).toBeDisabled();
  });

  test("cards that could not be read are listed by their text", async () => {
    const card = lead({ full_name: null, excerpt: "E'lon: ertaga dars bo'lmaydi", status: null, is_processed: false });
    serveLeads(leadPage([card]));
    renderApp(<LeadsPage />, { at: "/lidlar?unrecognized=true" });
    expect(await screen.findByText("1 ta kartochka")).toBeInTheDocument();
    expect(rows().map((row) => row.textContent)).toEqual(["E'lon: ertaga dars bo'lmaydiMeta formaKecha 17:05"]);
  });
});

describe("the card of a lead", () => {
  const open = (answer: Schema<"LeadDetail"> | null, { role = "rahbar", at = "/lidlar/7" }: { role?: User["role"]; at?: string } = {}) =>
    renderApp(
      <Routes>
        <Route path="/lidlar/:id" element={<LeadPage />} />
      </Routes>,
      { at, role, data: answer ? { "/api/leads/7": answer } : {} },
    );
  const card = (title: string) =>
    plain(screen.getByRole("heading", { level: 2, name: title }).closest("section")?.textContent);

  test("tells who it is, what happened and what was written, and gives the number to call", () => {
    open(detail());
    expect(screen.getByRole("heading", { level: 1, name: "Karimova Nilufar" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /123.45.67/ })).toHaveAttribute("href", "tel:+998001234567");
    expect(card("Tarix")).toBe(
      "TarixBirinchi javob 16 soat 7 daqiqa ichida berilgan, shundan ish vaqti 1 soat 7 daqiqa." +
        "Lid keldiMeta forma, kecha 17:05Keladiertaga keladiAziza, bugun 09:12",
    );
    expect(card("Vaucher tizimi")).toBe("Vaucher tizimiYo'qVaucher tizimida bunday odam topilmadi.");
  });

  test.each([
    ["one that fits says so quietly", { age: 24, is_eligible: true }, "24kursga mos"],
    ["too young or too old stands out", { age: 15, is_eligible: false }, "15kursga mos emas"],
    ["when it is not known whether it fits, nothing is claimed", { age: 70, is_eligible: null }, "70"],
    ["nobody wrote it", { age: null, is_eligible: null }, "yozilmagan"],
  ])("the age: %s", (_, change, text) => {
    open(detail({ lead: lead(change) }));
    expect(screen.getByText("Yosh").nextElementSibling?.textContent).toBe(text);
    expect(screen.getByText("Yosh").nextElementSibling?.querySelectorAll("svg")).toHaveLength(change.is_eligible === false ? 1 : 0);
  });

  test("shows what strangers wrote as plain text with its lines", () => {
    const text = "Ism: <img src=x onerror=alert(1)>\n<b>kurs</b>";
    open(
      detail({
        raw_text: text,
        events: [event({ kind: "comment", text: "<script>alert(2)</script>\n2 marta qildim" })],
      }),
    );
    const raw = screen.getByText(/onerror/);
    expect(raw.textContent).toBe(text);
    expect(raw).toHaveClass("whitespace-pre-wrap");
    expect(screen.getByText(/alert\(2\)/).textContent).toBe("<script>alert(2)</script>\n2 marta qildim");
    expect(document.querySelector("section img, section script, section b")).toBeNull();
  });

  test("a masked or mistyped number is not a link", () => {
    open(
      detail({
        phones: [
          { number: "+998 00 *** ** 67", is_primary: true, is_valid: true },
          { number: "00 12 34", is_primary: false, is_valid: false },
        ],
      }),
      { role: "operator" },
    );
    expect(screen.getByText("+998 00 *** ** 67")).toBeInTheDocument();
    expect(screen.getByText("noto'g'ri yozilgan")).toBeInTheDocument();
    expect(document.querySelector("a[href^='tel:']")).toBeNull();
  });

  test("says why the panel thinks that the person is in the voucher system, and what to compare", () => {
    const citizen: Schema<"Citizen"> = {
      full_name: "Rahimova Nilufar Anvar qizi",
      raw_name: "Раҳимова Нилуфар Анвар қизи",
      phones: ["+998007654321"],
      district: { id: 4, name: "Yunusobod", region: "Toshkent shahri" },
      raw_district: "Юнусобод тумани",
      institution: "Тошкент таълим академияси",
      course: { id: 3, name: "Massaj" },
      raw_direction: "Массаж",
      status: "oqiyapti",
      raw_status: "Ўқимоқда",
      added_on: "2026-11-05",
      voucher_on: "2026-11-13",
      group: { id: 12, code: "MAS-07" },
    };
    const match: Schema<"MatchOut"> = {
      is_found: true,
      to_check: true,
      rule: "Q3",
      flags: ["tekshirib_koring", "bir_nechta_nomzod"],
      similarity: 0.6,
      others: 2,
      has_same_phone: false,
      reason: null,
      citizen,
    };
    const { unmount } = open(detail({ match }));
    const text = card("Vaucher tizimi");
    expect(text).toContain("BorTekshirib ko'ring");
    expect(text).toContain("lekin familiyasi boshqa. Yana 2 kishi ham shunday mos keladi, eng yaqini tanlangan.");
    expect(text).toContain("familiyasi boshqaKarimova NilufarRahimova Nilufar Anvar qizi");
    expect(text).toContain("HolatiO'qiyaptiVaucher berilgan13-noyabr");
    expect(screen.getByRole("link", { name: "MAS-07" })).toHaveAttribute("href", "/guruhlar/12");
    unmount();

    // The page of the group is closed to an operator
    open(detail({ match }), { role: "operator" });
    expect(screen.getByText("MAS-07").closest("a")).toBeNull();
  });

  test("a lead that nobody has called says so, together with the time of waiting", () => {
    open(detail({ lead: neglected, events: [], status_at: null, first_response_sec: null }));
    expect(screen.getByText("5 ish soati javobsiz")).toBeInTheDocument();
    expect(card("Tarix")).toBe("TarixLid keldiMeta forma, kecha 17:05Hali hech kim javob bermagan");
  });

  test("without the answers of that time the card does not say that nobody has called", () => {
    const unknown = { ...neglected, is_neglected: false, waiting_sec: null };
    open(detail({ lead: unknown, events: [], is_work_known: false, status_at: null, first_response_sec: null }));
    expect(card("Tarix")).toContain("Javob berilgani noma'lum: shu vaqtdagi reaksiya va izohlar hali yuklanmagan");
    expect(card("Tarix")).not.toContain("Hali hech kim javob bermagan");
  });

  test("other applications of the person keep the way back to the list", () => {
    const other = { id: 5, received_at: "2026-12-01T05:00:00Z", course: null, raw_course: null, status: "rad_etdi" as const };
    open(detail({ other_applications: [other] }), { at: "/lidlar/7?status=keladi&page=3" });
    const list = screen.getByRole("list", { name: "Shu odamning boshqa arizalari" });
    expect(within(list).getByRole("link")).toHaveAttribute("href", "/lidlar/5?status=keladi&page=3");
    expect(screen.getByRole("link", { name: "Orqaga" })).toHaveAttribute("href", "/lidlar?status=keladi&page=3");
  });

  test("a card that could not be read shows its text and why it does not count", () => {
    const answer = detail({ parse_state: "unrecognized", raw_text: "E'lon: ertaga dars bo'lmaydi", match: null, events: [] });
    open(answer);
    expect(screen.getByRole("heading", { level: 1, name: "Tanilmagan kartochka" })).toBeInTheDocument();
    expect(screen.getByText("E'lon: ertaga dars bo'lmaydi")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Vaucher tizimi" })).not.toBeInTheDocument();
  });

  test("without a voucher list there is no answer, not a no", () => {
    open(detail({ match: null }));
    expect(screen.getByRole("heading", { name: "Vaucher ro'yxati yuklanmagan" })).toBeInTheDocument();
    expect(screen.queryByText("Yo'q")).not.toBeInTheDocument();
  });

  test("an unknown lead is explained, and there is a way to the list", async () => {
    vi.stubGlobal("fetch", () =>
      Promise.resolve(Response.json({ detail: { code: "not_found", params: {} } }, { status: 404 })),
    );
    const { unmount } = open(null, { at: "/lidlar/99?period=30d" });
    expect(await screen.findByRole("heading", { level: 1, name: "Bunday lid topilmadi" })).toBeInTheDocument();
    expect(screen.getByText("Havola eskirgan yoki xato yozilgan bo'lishi mumkin.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Lidlar ro'yxati" })).toHaveAttribute("href", "/lidlar?period=30d");
    unmount();
    // Not a number: the server is not even asked. An operator may also have got the link from a colleague.
    open(null, { at: "/lidlar/abc", role: "operator" });
    expect(screen.getByRole("heading", { level: 1, name: "Bunday lid topilmadi" })).toBeInTheDocument();
    expect(screen.getByText("Havola eskirgan yoki bu lid bilan siz ishlamagansiz.")).toBeInTheDocument();
  });
});
