import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { Schema } from "@/api/types";
import { renderApp, showWideLayout } from "@/test-utils";
import VouchersPage from "../VouchersPage";

type Row = Schema<"MatchRow">;
type Match = Schema<"MatchOut">;
type Counts = Schema<"MatchCounts">;

beforeEach(() => vi.setSystemTime(new Date("2026-12-22T04:41:00Z")));
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const massage = { id: 3, name: "Massaj" };

const citizen: Schema<"Citizen"> = {
  full_name: "Choriyeva Shoira Sardor qizi",
  raw_name: "ЧОРИЕВА ШОИРА САРДОР ҚИЗИ",
  phones: ["+998008641655"],
  district: { id: 29, name: "Qibray", region: "Toshkent viloyati" },
  raw_district: "Қибрай тумани",
  institution: "Тошкент таълим академияси",
  course: massage,
  raw_direction: "Массаж",
  status: "tugatgan",
  raw_status: "Ўқишни тугатган",
  added_on: "2026-10-17",
  voucher_on: "2026-10-21",
  group: { id: 31, code: "MAS-07" },
};

const doubtful: Match = {
  is_found: true,
  to_check: true,
  rule: "Q3",
  flags: ["tekshirib_koring"],
  similarity: 0.61, // of the full names: the surname is another one
  others: 0,
  has_same_phone: false,
  reason: null,
  citizen,
};
const missing: Match = {
  ...doubtful,
  is_found: false,
  to_check: false,
  rule: null,
  flags: [],
  others: null,
  has_same_phone: null,
  reason: "only_phone",
  citizen: null,
};

const shoira: Row = {
  id: 7977,
  received_at: "2026-12-22T04:16:15Z",
  place: null,
  full_name: "Vohidova Shoira",
  raw_name: "Vohidova Shoira",
  phones: ["+998004207557", "+998004207558"],
  courses: [massage],
  raw_course: "MASSAJ",
  match: doubtful,
};
const xurshid: Row = {
  ...shoira,
  id: 7974,
  full_name: null,
  raw_name: "Xurshid (usta)",
  phones: [],
  courses: [],
  raw_course: "payvandlash",
  match: missing,
};

const counts: Counts = {
  total: 317,
  found: 255,
  not_found: 62,
  to_check: 130,
  several: 56,
  rules: { Q1: 60, Q2a: 3, Q2b: 1, Q3: 192 },
};

const rules: Schema<"MatchRules"> = {
  added_since: "2026-08-01",
  voucher_since: "2026-07-15",
  q3_enabled: true,
  q3_only_incomplete: false,
};

const meta: Schema<"Meta"> = {
  organization: null,
  courses: [{ ...massage, is_active: true }],
  districts: [{ id: 29, name: "Qibray", region: "Toshkent viloyati", is_active: true }],
  sources: [],
  operators: [],
  first_day: "2026-07-01",
  last_day: "2026-12-22",
  has_work: true,
  freshness: [{ kind: "sheet", last_import_at: null, data_until: null, as_of: null, is_stale: true, limit_days: 7 }],
};

const answer = (items: Row[], patch: Partial<Counts> = {}): Schema<"MatchPage"> => ({
  items,
  total: items.length,
  page: 1,
  page_size: 50,
  counts: { ...counts, ...patch },
  rules,
});

/** Address of the API for what stands in the address of the page; the filters come first, then the page's own. */
const path = (own: string, filters = "from=2026-12-16&to=2026-12-22") =>
  `/api/matching?${filters}&${own}&page=1&page_size=50`;

const open = (answers: Record<string, Schema<"MatchPage">>, at = "/vaucher", role: "rahbar" | "admin" = "rahbar") =>
  renderApp(<VouchersPage />, { at, role, data: { "/api/meta": meta, ...answers } });

const figures = () => screen.getAllByRole("radio", { name: /\d|—/ }).map((radio) => radio.closest("label")?.textContent);

/** The sentence beside the button «Qoidalar». */
const doubts = () => screen.getByRole("button", { name: "Qoidalar" }).previousElementSibling?.textContent;

describe("the table", () => {
  test("says at once how many are there and how many of them need a look", () => {
    open({ [path("subject=leads")]: answer([shoira, xurshid]) });
    expect(figures()).toEqual(["317Jami", "255Bor", "62Yo'q", "130Tekshirib ko'ring"]);
    expect(doubts()).toBe("«Bor» deyilgan 255 tadan 130 tasini tekshirib ko'ring, yana 56 tasida bir nechta nomzod bor.");
    // Only 69 are certain: 255 without those to be checked and those with several candidates
    const bar = screen.getByRole("img", {
      name: "Bor: 69, bor, lekin bir nechta nomzod: 56, bor, lekin tekshirib ko'ring: 130, yo'q: 62",
    });
    // What is seen is what is said: the full green is as long as these 69
    expect([...bar.children].map((part) => (part as HTMLElement).style.flexGrow)).toEqual(["69", "56", "130", "62"]);
    expect(bar.firstElementChild).toHaveClass("bg-keladi");
    expect(bar.firstElementChild).not.toHaveClass("opacity-40");
  });

  test("says only what there is to say about the doubtful ones", () => {
    const say = (patch: Partial<Counts>) => {
      const { unmount } = open({ [path("subject=leads")]: answer([shoira], patch) });
      const text = doubts();
      unmount();
      return text;
    };
    expect(say({ several: 0 })).toBe("«Bor» deyilgan 255 tadan 130 tasini tekshirib ko'ring.");
    expect(say({ to_check: 0 })).toBe("«Bor» deyilgan 255 tadan 56 tasida bir nechta nomzod bor.");
    expect(say({ to_check: 0, several: 0 })).toBe("");
  });

  test("a phone shows name, number, course, answer, rule and mark of everybody", () => {
    open({ [path("subject=leads")]: answer([shoira, xurshid]) });
    const rows = within(screen.getByRole("list", { name: "Lidlar" })).getAllByRole("listitem");
    expect(rows[0]).toHaveTextContent(/^Vohidova ShoiraQ3Bor\+998 00 420 75 57.*MassajTekshirib ko'ring$/);
    expect(rows[1]).toHaveTextContent(/^Xurshid \(usta\)Yo'q—payvandlash$/);
  });

  test("the wide layout has the six columns of the owner and no other", () => {
    showWideLayout();
    open({ [path("subject=leads")]: answer([shoira, xurshid]) });
    expect(screen.getAllByRole("columnheader").map((header) => header.textContent)).toEqual([
      "F.I.Sh.",
      "Telefon",
      "Kurs",
      "Bor / yo'q",
      "Qoida",
      "Belgi",
    ]);
    expect(screen.getByRole("cell", { name: "Q3 ism va kurs" })).toBeInTheDocument();
  });

  test("what somebody typed as a name or a course may break anywhere, a known course only between words", () => {
    const link = `https://t.me/${"a".repeat(400)}`;
    open({ [path("subject=leads")]: answer([shoira, { ...xurshid, raw_name: link, raw_course: `${link}/kurs` }]) });
    expect(screen.getByText(link)).toHaveClass("[overflow-wrap:anywhere]");
    expect(screen.getByText(`${link}/kurs`)).toHaveClass("[overflow-wrap:anywhere]");
    expect(screen.getByText("Massaj")).not.toHaveClass("[overflow-wrap:anywhere]");
  });

  test("a tap on a figure shows those people; then the page says what to do with the doubtful ones", async () => {
    const { router } = open({
      [path("subject=leads")]: answer([shoira, xurshid]),
      [path("subject=leads&result=check")]: answer([shoira]),
    });
    await userEvent.click(screen.getByRole("radio", { name: /Tekshirib ko'ring/ }));
    expect(router.state.location.search).toBe("?result=check");
    expect(screen.getByText("Qatorni bosib, ikki tomonni solishtiring: bitta odammi?")).toBeInTheDocument();
    expect(screen.getAllByRole("listitem")).toHaveLength(1);

    await userEvent.click(screen.getByRole("radio", { name: /Jami/ }));
    expect(router.state.location.search).toBe("");
  });

  test("the sheet knows no dates and districts, so it is only filtered by course", async () => {
    const sheet = { ...shoira, received_at: null, place: { sheet_name: "Yozilganlar", row_number: 13, note: "kiritildi" } };
    const { router } = open(
      {
        [path("subject=leads", "from=2026-12-16&to=2026-12-22&district_id=29")]: answer([shoira]),
        [path("subject=sheet")]: answer([sheet]),
      },
      "/vaucher?district_id=29",
    );
    await userEvent.click(screen.getByRole("radio", { name: "Kursga yozilganlar" }));
    // The district stays in the address for the next page, but does not narrow the sheet
    expect(router.state.location.search).toBe("?district_id=29&subject=sheet");
    expect(within(screen.getByRole("group", { name: "Filtrlar" })).getAllByRole("button")).toHaveLength(1);
    expect(screen.getByRole("list", { name: "Kursga yozilganlar" })).toBeInTheDocument();
  });
});

describe("one row, opened", () => {
  const at = (id: number) => `/vaucher?row=${id}`;

  test("shows both people side by side and what differs", () => {
    open({ [path("subject=leads")]: answer([shoira]) }, at(shoira.id));
    const window = screen.getByRole("dialog", { name: "Vohidova Shoira" });
    expect(
      within(window).getByText(
        "Tanlangan kursga 2026-yil 15-iyuldan boshlab vaucher olganlar orasida shu ismli odam bor, lekin familiyasi boshqa.",
      ),
    ).toBeInTheDocument();
    const cells = within(within(window).getByRole("table")).getAllByRole("row").map((row) => [...row.children].map((cell) => cell.textContent));
    expect(cells).toEqual([
      ["Lidda", "Vaucher tizimida"],
      ["F.I.Sh.familiyasi boshqa"],
      ["Vohidova Shoira", "Choriyeva Shoira Sardor qizi"],
      ["Telefonboshqa"],
      ["+998\u00a000\u00a0420\u00a075\u00a057+998\u00a000\u00a0420\u00a075\u00a058", "+998\u00a000\u00a0864\u00a016\u00a055"],
      ["Kursmos"],
      ["Massaj", "Massaj"],
    ]);
    const facts = within(window).getAllByRole("definition").map((value) => value.textContent);
    expect(facts).toEqual([
      "O'qishni tugatgan",
      "21-oktabr",
      "17-oktabr",
      "Qibray",
      "Тошкент таълим академияси",
      "MAS-07",
      "Bugun 09:16",
    ]);
    expect(within(window).getByRole("link", { name: "MAS-07" })).toHaveAttribute("href", "/guruhlar/31");
    expect(within(window).getByRole("link", { name: "Lid kartochkasini ochish" })).toHaveAttribute("href", "/lidlar/7977");
    expect(within(window).getByRole("link", { name: /420\s75\s57$/ })).toHaveAttribute("href", "tel:+998004207557");
  });

  test("says why nobody was found, and a masked number cannot be called", () => {
    const hidden = { ...xurshid, phones: ["+998 00 *** ** 74"] };
    open({ [path("subject=leads")]: answer([hidden]) }, at(hidden.id));
    const window = screen.getByRole("dialog", { name: "Xurshid (usta)" });
    expect(window).toHaveTextContent("Telefoni vaucher tizimida bor, lekin boshqa ism-familiyada.");
    expect(window).toHaveTextContent("+998 00 *** ** 74");
    expect(within(window).queryByRole("table")).not.toBeInTheDocument();
    expect(within(window).getAllByRole("link").map((link) => link.textContent)).toEqual(["Lid kartochkasini ochish"]);
  });

  test.each<[string, Partial<Match>, string]>([
    ["the full name is only alike", { rule: "Q1", similarity: 0.92 }, "o'xshash, bir xil emas"],
    ["the phone is the same, the first name has an ending", { rule: "Q2a", similarity: null }, "o'xshash, bir xil emas"],
    ["the only person with this first name", { rule: "Q2b", similarity: null }, "ismi mos, familiyasi yozilmagan"],
    ["the first name on this course", { rule: "Q3", similarity: null }, "ismi mos, familiyasi yozilmagan"],
    ["another surname", { rule: "Q3", similarity: 0.61 }, "familiyasi boshqa"],
  ])("what the names have in common: %s", (_, patch, verdict) => {
    open({ [path("subject=leads")]: answer([{ ...shoira, match: { ...doubtful, ...patch } }]) }, at(shoira.id));
    const names = within(screen.getByRole("dialog")).getAllByRole("rowheader")[0];
    expect(names).toHaveTextContent(`F.I.Sh.${verdict}`);
  });

  test("a difference is no warning when the full name was the same", () => {
    const sure: Match = { ...doubtful, to_check: false, rule: "Q1", flags: [], similarity: 1 };
    open({ [path("subject=leads")]: answer([{ ...shoira, match: sure }]) }, at(shoira.id));
    const table = within(screen.getByRole("dialog")).getByRole("table");
    expect(within(table).getAllByRole("rowheader").map((label) => label.textContent)).toEqual(["F.I.Sh.mos", "Telefonboshqa", "Kursmos"]);
    expect(table.querySelector(".text-warn")).toBeNull();
  });

  test("closing leads back to the same list", async () => {
    const { router } = open({ [path("subject=leads&result=check")]: answer([shoira]) }, "/vaucher?result=check");
    await userEvent.click(screen.getByRole("link", { name: /Vohidova/ }));
    expect(router.state.location.search).toBe("?result=check&row=7977");
    await userEvent.click(screen.getByRole("button", { name: "Yopish" }));
    await waitFor(() => expect(router.state.location.search).toBe("?result=check"));
    expect(screen.queryByRole("heading", { name: "Vohidova Shoira" })).not.toBeInTheDocument();
  });

  test("a link to a row can be closed too, without leaving the page", async () => {
    const { router } = open({ [path("subject=leads")]: answer([shoira]) }, at(shoira.id));
    await userEvent.click(screen.getByRole("button", { name: "Yopish" }));
    expect(router.state.location.pathname + router.state.location.search).toBe("/vaucher");
  });

  test("a row that the list does not have any more is forgotten, or its window would pop up with other filters", async () => {
    const { router } = open({ [path("subject=leads&result=found")]: answer([shoira]) }, "/vaucher?result=found&row=1");
    await waitFor(() => expect(router.state.location.search).toBe("?result=found"));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});

test("the rules are explained with the number of people each of them has found", async () => {
  open({ [path("subject=leads")]: answer([shoira]) });
  await userEvent.click(screen.getByRole("button", { name: "Qoidalar" }));
  const help = screen.getByRole("dialog", { name: "Qoidalar qanday ishlaydi" });
  expect(within(help).getAllByRole("heading", { level: 3 }).map((heading) => heading.textContent)).toEqual([
    "Q1Ism-familiya mos60 ta",
    "Q2Lidda faqat ism yozilgan4 ta",
    "Q3Shu kursda shu ismli odam192 ta",
  ]);
  expect(within(help).getByText(/^Tizimga 2026-yil 1-avgustdan boshlab qo'shilganlar/)).toBeInTheDocument();
  expect(within(help).getByText(/^Lid tanlagan kursga 2026-yil 15-iyuldan boshlab vaucher olganlar/)).toBeInTheDocument();
  expect(within(help).getByText(/^Telefoni mos kelmagan yoki ismi ozgina boshqacha yozilgan bo'lsa/)).toBeInTheDocument();
  expect(within(help).getByText(/^Familiyasi boshqa yoki telefoni mos kelmagan bo'lsa/)).toBeInTheDocument();
});

test("the help follows the switches of the third rule", async () => {
  const say = async (patch: Partial<Schema<"MatchRules">>) => {
    const page = { ...answer([shoira]), rules: { ...rules, ...patch } };
    const { unmount } = open({ [path("subject=leads")]: page });
    await userEvent.click(screen.getByRole("button", { name: "Qoidalar" }));
    const text = screen.getAllByRole("listitem").at(-1)?.textContent ?? "";
    unmount();
    return text;
  };
  expect(await say({ q3_enabled: false })).toContain("Bu qoida sozlamada o'chirib qo'yilgan.");
  const narrow = await say({ q3_only_incomplete: true });
  expect(narrow).toContain("Faqat familiyasi yozilmagan lidlar uchun.");
  expect(narrow).toContain("Telefoni mos kelmagan bo'lsa, yonida «tekshirib ko'ring» turadi");
  expect(narrow).not.toContain("Familiyasi boshqa");
});

describe("nothing to show", () => {
  const nothing = (own: string, at: string, patch: Partial<Counts> = {}) => {
    const { unmount } = open({ [path(own)]: answer([], patch) }, at);
    const text = screen.getAllByRole("heading", { level: 2 }).at(-1)?.textContent;
    unmount();
    return text;
  };
  const NOBODY = { total: 0, found: 0, not_found: 0, to_check: 0, several: 0 };

  test("every empty list says why", () => {
    expect(nothing("subject=leads&result=check", "/vaucher?result=check", { to_check: 0 })).toBe("Tekshiriladigan qator yo'q");
    expect(nothing("subject=leads&result=not_found", "/vaucher?result=not_found", { not_found: 0 })).toBe(
      "Bu ro'yxatdagi hamma vaucher tizimida bor",
    );
    expect(nothing("subject=leads&q=Zebo", "/vaucher?q=Zebo", NOBODY)).toBe("«Zebo» bo'yicha hech kim topilmadi");
    expect(nothing("subject=leads", "/vaucher", NOBODY)).toBe("Bu filtr bo'yicha hech narsa yo'q");
    expect(nothing("subject=sheet", "/vaucher?subject=sheet", NOBODY)).toBe("Yozilganlar jadvali yuklanmagan");
  });

  test("without a voucher list there are no answers, not even a no", () => {
    const unknown = { found: null, not_found: null, to_check: null, several: null, rules: null };
    open({ [path("subject=leads")]: answer([{ ...shoira, match: null }], unknown) }, "/vaucher", "admin");
    expect(screen.getByRole("heading", { name: "Vaucher ro'yxati yuklanmagan" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Import sahifasini ochish" })).toBeInTheDocument();
    expect(screen.queryByText("Yo'q")).not.toBeInTheDocument();
  });
});

test("the Excel file has exactly what the screen shows", async () => {
  const calls: [string, unknown][] = [];
  vi.stubGlobal("fetch", (address: string, init: RequestInit) => {
    calls.push([`${init.method ?? "GET"} ${address}`, init.body ? JSON.parse(init.body as string) : null]);
    return Promise.resolve(
      address === "/api/reports"
        ? Response.json({ id: 12, file_name: "Vaucher solishtirish.xlsx" }, { status: 201 })
        : new Response("xlsx"),
    );
  });
  URL.createObjectURL = () => "blob:report";
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);

  open(
    { [path("subject=leads&result=check&q=ali", "from=2026-12-22&to=2026-12-22&course_id=3&operator_id=5")]: answer([shoira]) },
    "/vaucher?period=today&course_id=3&operator_id=5&result=check&q=ali",
  );
  await userEvent.click(screen.getByRole("button", { name: "Excel" }));
  await waitFor(() => expect(calls.map(([call]) => call)).toEqual(["POST /api/reports", "GET /api/reports/12/file"]));
  expect(calls[0]?.[1]).toEqual({
    kind: "matching_xlsx",
    from: "2026-12-22",
    to: "2026-12-22",
    course_id: [3],
    district_id: [],
    source_id: [],
    operator_id: [5],
    subject: "leads",
    result: "check",
    q: "ali",
  });
});
