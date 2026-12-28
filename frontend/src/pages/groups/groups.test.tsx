import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { Schema } from "@/api/types";
import { renderApp, showWideLayout } from "@/test-utils";
import GroupsPage from "../GroupsPage";
import GroupPage from "./GroupPage";
import { describeEnd, describeShortage, type Group, type Limits, type Mark, type Student } from "./hours";
import { examPath, groupsPath, readList, readMarks } from "./lists";

beforeEach(() => vi.setSystemTime(new Date("2026-12-22T04:41:00Z")));
afterEach(() => vi.useRealTimers());

const limits: Limits = { group_hours: 120, min_attendance_hours: 60, recent_days: 30 };

/** What the API says about the hours of a student. */
const hours = (attended_hours: number, held_hours: number) => {
  const left_hours = limits.group_hours - held_hours;
  return {
    attended_hours,
    held_hours,
    attendance: attended_hours / held_hours,
    left_hours,
    missing_hours: Math.max(limits.min_attendance_hours - attended_hours, 0),
    reachable_hours: attended_hours + left_hours,
    projected_hours: (attended_hours / held_hours) * limits.group_hours,
  };
};

const student = (patch: Partial<Student> = {}): Student => ({
  id: 875,
  full_name: "Olimov Sirojiddin G'ayrat o'g'li",
  phones: [],
  group: { id: 27, code: "SMM-03" },
  course: { id: 6, name: "SMM" },
  ...hours(52, 120),
  last_lesson_on: "2026-12-21",
  mark: "not_admitted",
  ...patch,
});

/** A group without any attendance, and what is known about its students. */
const SILENT = { held_hours: null, average_attendance: null, problems: null, last_lesson_on: null, is_finished: null };
const UNKNOWN = {
  attended_hours: null,
  held_hours: null,
  attendance: null,
  left_hours: null,
  missing_hours: null,
  reachable_hours: null,
  projected_hours: null,
  last_lesson_on: null,
  mark: null,
};

const group = (patch: Partial<Group> = {}): Group => ({
  id: 25,
  code: "TIK-03",
  course: { id: 7, name: "Tikuvchilik" },
  starts_on: "2026-11-17",
  ends_on: "2026-12-28",
  planned_hours: 120,
  held_hours: 104,
  students: 26,
  average_attendance: 0.8247,
  is_finished: false,
  days_left: 6,
  last_lesson_on: "2026-12-22",
  problems: { not_admitted: 0, impossible: 2, pace: 0 },
  ...patch,
});

describe("why the hours are not enough", () => {
  const reason = (mark: Mark | null, attended: number, held: number) =>
    describeShortage(student({ mark, ...hours(attended, held) }), limits);

  test("in words and numbers", () => {
    expect(reason("not_admitted", 52, 120)).toBe("60 soat kerak edi, 8 soat yetmadi.");
    expect(reason("impossible", 36, 100)).toBe("Qolgan 20 soatga kelsa ham 56 soat bo'ladi.");
    expect(reason("pace", 12, 28)).toBe("Shu sur'atda 51,4 soat bo'ladi, yana 48 soat kerak.");
    expect(reason("pace", 0, 4)).toBe("Shu sur'atda 0 soat bo'ladi, yana 60 soat kerak.");
    expect(reason("good", 80, 104)).toBeNull();
    expect(describeShortage(student(UNKNOWN), limits)).toBeNull();
  });

  test("rounding never makes too few hours look like enough", () => {
    expect(reason("not_admitted", 59.97, 120)).toBe("60 soat kerak edi, 0,1 soat yetmadi.");
    expect(reason("impossible", 29.98, 90)).toBe("Qolgan 30 soatga kelsa ham 59,9 soat bo'ladi.");
    // 44,99 of 90 hours lead to 59,98 of 120
    expect(reason("pace", 44.985, 90)).toBe("Shu sur'atda 59,9 soat bo'ladi, yana 15,1 soat kerak.");
    // Exact halves stay what they are
    expect(reason("not_admitted", 59.5, 120)).toBe("60 soat kerak edi, 0,5 soat yetmadi.");
  });
});

test("when a group ends, or ended", () => {
  expect(describeEnd(group())).toBe("6 kun qoldi");
  expect(describeEnd(group({ days_left: 0 }))).toBe("bugun tugaydi");
  expect(describeEnd(group({ days_left: -3 }))).toBe("muddati 3 kun oldin tugagan");
  expect(describeEnd(group({ days_left: null, ends_on: null }))).toBeNull();
  expect(describeEnd(group({ is_finished: true, days_left: null, last_lesson_on: "2026-12-18" }))).toBe("18-dekabrda tugagan");
});

test("the address says which list is open, in the words of the API", () => {
  const read = (address: string) => {
    const params = new URLSearchParams(address);
    return [readList(params), readMarks(params)];
  };
  expect(read("")).toEqual(["active", []]);
  expect(read("progress=finished")).toEqual(["finished", []]);
  expect(read("progress=unknown")).toEqual(["unknown", []]);
  expect(read("progress=boshqa")).toEqual(["active", []]);
  expect(read("mark=not_admitted")).toEqual(["not_admitted", ["not_admitted"]]);
  expect(read("mark=pace")).toEqual(["at_risk", ["pace"]]);
  expect(read("mark=pace&mark=impossible")).toEqual(["at_risk", ["impossible", "pace"]]);
  expect(read("mark=boshqa")).toEqual(["active", []]);
});

test("the page number of the address belongs to the open list, whichever it is", () => {
  const ask = (address: string) => {
    const params = new URLSearchParams(address);
    return [groupsPath([], params), examPath([], params)];
  };
  expect(ask("page=2")[0]).toBe("/api/groups?progress=active&page=2&page_size=200");
  expect(ask("progress=finished&page=3")[0]).toBe("/api/groups?progress=finished&page=3&page_size=200");
  // The students are on their second page; of the groups only the numbers are needed
  expect(ask("mark=not_admitted&page=2")).toEqual([
    "/api/groups?page=1&page_size=1",
    "/api/groups/exam?mark=not_admitted&page=2&page_size=200",
  ]);
});

describe("the page", () => {
  const meta: Schema<"Meta"> = {
    organization: null,
    courses: [{ id: 7, name: "Tikuvchilik", is_active: true }],
    districts: [],
    sources: [],
    operators: [],
    first_day: "2026-07-01",
    last_day: "2026-12-22",
    has_work: true,
    freshness: [{ kind: "attendance", last_import_at: "2026-12-22T04:00:00Z", data_until: null, as_of: null, is_stale: false, limit_days: 7 }],
  };
  const groupPage = (items: Group[], known: Partial<Schema<"GroupCounts">> = {}): Schema<"GroupPage"> => ({
    items,
    total: items.length,
    page: 1,
    page_size: 200,
    counts: { active: 10, finished: 30, unknown: 0, ...known },
    limits,
  });
  const counts = { not_admitted: 27, impossible: 8, pace: 22 };
  const studentPage = (items: Student[], known: Schema<"ProblemCounts"> | null = counts): Schema<"StudentPage"> => ({
    items,
    total: items.length,
    page: 1,
    page_size: 200,
    counts: known,
    limits,
  });
  /** What the page asks beside the open list: the numbers of the others. */
  const NUMBERS = {
    "/api/meta": meta,
    "/api/groups?progress=active&page=1&page_size=200": groupPage([group()]),
    "/api/groups?page=1&page_size=1": groupPage([group()]),
    "/api/groups/exam?page=1&page_size=1": studentPage([student()]),
    "/api/groups/exam?all_groups=true&page=1&page_size=1": studentPage([student()], { ...counts, impossible: 11 }),
  };
  const open = (answers: Record<string, unknown>, at = "/guruhlar", role: "rahbar" | "admin" = "rahbar") =>
    renderApp(<GroupsPage />, { at, role, data: { ...NUMBERS, ...answers } });
  const figures = () => screen.getAllByRole("radio").map((radio) => radio.closest("label")?.textContent);

  test("starts with the groups that are studying now, as the API orders them, and the numbers of all lists", () => {
    const nameless = group({ id: 26, code: "BUX-06", course: null, held_hours: 4, average_attendance: null, problems: null });
    open({ "/api/groups?progress=active&page=1&page_size=200": groupPage([group(), nameless]) });
    expect(figures()).toEqual(["10O'qiyotgan guruhlar", "30Tugagan guruhlar", "27Imtihonga qo'yilmaydi", "30Xavf ostida"]);
    const rows = within(screen.getByRole("list", { name: "O'qiyotgan guruhlar" })).getAllByRole("listitem");
    expect(rows[0]).toHaveTextContent(/^TIK-03 Tikuvchilik2 ta xavf ostida.*6 kun qoldi104 \/ 120 soat$/);
    expect(rows[1]).toHaveTextContent(/^BUX-06 kursi tanilmagan.*davomat yuklanmagan.*$/);
    expect(within(rows[0] as HTMLElement).getByRole("link")).toHaveAttribute("href", "/guruhlar/25");
    // Neither a period nor anything else that has no effect here
    expect(within(screen.getByRole("group", { name: "Filtrlar" })).getAllByRole("button")).toHaveLength(1);
  });

  test("a group is as red in the list as on its own page: when somebody is beyond help", () => {
    const slow = group({ id: 26, code: "BUX-06", problems: { not_admitted: 0, impossible: 0, pace: 3 } });
    open({ "/api/groups?progress=active&page=1&page_size=200": groupPage([group(), slow]) });
    expect(screen.getByText("2 ta xavf ostida")).toHaveClass("text-danger"); // both cannot reach the hours any more
    expect(screen.getByText("3 ta xavf ostida")).toHaveClass("text-warn");
  });

  test("a course without groups: this page has no period, so nobody is told to make it longer", () => {
    const none = { not_admitted: 0, impossible: 0, pace: 0 };
    open(
      {
        "/api/groups?course_id=0&progress=active&page=1&page_size=200": groupPage([], { active: 0, finished: 0 }),
        "/api/groups/exam?course_id=0&page=1&page_size=1": studentPage([], none),
      },
      "/guruhlar?course_id=0",
    );
    expect(screen.getByText("Filtrlarni o'zgartiring yoki tozalang.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Filtrlarni tozalash" })).toBeInTheDocument();
  });

  test("groups without attendance are a list of their own: they are neither running nor at 0 hours", async () => {
    const silent = group({ id: 33, code: "VIZ-02", course: null, ...SILENT });
    const { router } = open({
      "/api/groups?progress=active&page=1&page_size=200": groupPage([group()], { unknown: 2 }),
      "/api/groups?progress=unknown&page=1&page_size=200": groupPage([silent], { unknown: 2 }),
    });
    expect(figures()).toEqual([
      "10O'qiyotgan guruhlar",
      "30Tugagan guruhlar",
      "2Davomati yo'q",
      "27Imtihonga qo'yilmaydi",
      "30Xavf ostida",
    ]);
    await userEvent.click(screen.getByRole("radio", { name: /Davomati yo'q/ }));
    expect(router.state.location.search).toBe("?progress=unknown");
    const row = within(screen.getByRole("list", { name: "Davomati yo'q" })).getByRole("listitem");
    expect(row).toHaveTextContent(/^VIZ-02 kursi tanilmagan26 o'quvchi.*6 kun qoldi$/);
    expect(row).not.toHaveTextContent(/120|soat|davomat/);
  });

  test("with the voucher list alone nobody can tell which groups are running", () => {
    const counts = { active: 0, finished: 0, unknown: 40 };
    open(
      {
        "/api/groups?progress=active&page=1&page_size=200": groupPage([], counts),
        "/api/groups/exam?page=1&page_size=1": studentPage([], null),
      },
      "/guruhlar",
      "admin",
    );
    expect(figures()).toEqual([
      "—O'qiyotgan guruhlar",
      "—Tugagan guruhlar",
      "40Davomati yo'q",
      "—Imtihonga qo'yilmaydi",
      "—Xavf ostida",
    ]);
    expect(screen.getByRole("heading", { name: "Davomat yuklanmagan" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Import sahifasini ochish" })).toHaveAttribute("href", "/import");
  });

  test("a tap on a figure opens its list: who, in which group, and why", async () => {
    const { router } = open({
      "/api/groups/exam?mark=not_admitted&page=1&page_size=200": studentPage([
        student(),
        student({ id: 1005, full_name: "Usmonova Oydin Alisher qizi", ...hours(36, 120) }),
        student({
          id: 717,
          full_name: "Davlatov Ravshan Mirzo o'g'li",
          group: { id: 29, code: "BUX-04" },
          course: null,
          ...hours(44, 120),
          last_lesson_on: "2026-12-18",
        }),
      ]),
    });
    await userEvent.click(screen.getByRole("radio", { name: /Imtihonga qo'yilmaydi/ }));
    expect(router.state.location.search).toBe("?mark=not_admitted");
    expect(
      screen.getByText(/^Guruhi 120 soatni tugatgan, o'zi 60 soatdan kam qatnashgan\. Oxirgi 30 kunda darsi bo'lgan/),
    ).toBeInTheDocument();
    const rows = within(screen.getByRole("list", { name: "Imtihonga qo'yilmaydi" })).getAllByRole("listitem");
    expect(rows.map((row) => row.textContent)).toEqual([
      "SMM-03 SMM21-dekabrda tugaganOlimov Sirojiddin G'ayrat o'g'li52 soat60 soat kerak edi, 8 soat yetmadi.",
      "Usmonova Oydin Alisher qizi36 soat60 soat kerak edi, 24 soat yetmadi.",
      "BUX-04 18-dekabrda tugaganDavlatov Ravshan Mirzo o'g'li44 soat60 soat kerak edi, 16 soat yetmadi.",
    ]);
    expect(screen.getByRole("link", { name: /SMM-03/ })).toHaveAttribute("href", "/guruhlar/27");
  });

  test("under the name is the number to call; the others of the person are beside it", () => {
    const called = student({ phones: ["+998001234567", "+998007654321"] });
    const masked = student({ id: 2, full_name: "Karimova Nilufar", phones: ["+998 00 *** ** 89"] });
    open(
      { "/api/groups/exam?mark=not_admitted&page=1&page_size=200": studentPage([called, masked, student({ id: 3 })]) },
      "/guruhlar?mark=not_admitted",
    );
    const rows = within(screen.getByRole("list", { name: "Imtihonga qo'yilmaydi" })).getAllByRole("listitem");
    const plain = rows.map((row) => row.textContent.replaceAll("\u00a0", " "));
    expect(plain[0]).toContain("Olimov Sirojiddin G'ayrat o'g'li+998 00 123 45 67, +998 00 765 43 2152 soat");
    expect(plain[1]).toContain("Karimova Nilufar+998 00 *** ** 8952 soat");
    expect(plain[2]).toContain("Olimov Sirojiddin G'ayrat o'g'li52 soat"); // nobody wrote a number of this one
    const links = rows.flatMap((row) => within(row).queryAllByRole("link", { name: /998/ }));
    expect(links.map((link) => link.getAttribute("href"))).toEqual(["tel:+998001234567"]);
  });

  test("those at risk can be narrowed to the hopeless ones and widened to old groups", async () => {
    const hopeless = student({ mark: "impossible", ...hours(36, 104) });
    const slow = student({ id: 2, group: { id: 31, code: "SMM-04" }, mark: "pace", ...hours(12, 28) });
    const exam = (own: string) => `/api/groups/exam?${own}&page=1&page_size=200`;
    const { router } = open(
      {
        [exam("mark=impossible&mark=pace")]: studentPage([hopeless, slow]),
        [exam("mark=impossible")]: studentPage([hopeless]),
        [exam("mark=impossible&all_groups=true")]: studentPage([hopeless], { ...counts, impossible: 11 }),
      },
      "/guruhlar?mark=impossible&mark=pace",
    );
    // In the order of the API: the group that ends first needs somebody first
    expect(screen.getAllByRole("link", { name: /soat$/ }).map((heading) => heading.textContent)).toEqual([
      "SMM-03 SMM104 / 120 soat",
      "SMM-04 SMM28 / 120 soat",
    ]);
    const chip = (name: string) => screen.getByRole("button", { name });
    expect(chip("Imkonsiz: 8")).toHaveAttribute("aria-pressed", "false");

    await userEvent.click(chip("Imkonsiz: 8"));
    expect(router.state.location.search).toBe("?mark=impossible");
    expect(screen.getByText("Qolgan 16 soatga kelsa ham 52 soat bo'ladi.")).toBeInTheDocument();

    await userEvent.click(chip("Eski guruhlar ham"));
    expect(router.state.location.search).toBe("?mark=impossible&all_groups=true");
    expect(screen.getByText(/Hamma guruhlar, eskilari ham\./)).toBeInTheDocument();
    await userEvent.click(chip("Imkonsiz: 11"));
    expect(router.state.location.search).toBe("?mark=impossible&mark=pace&all_groups=true");
  });

  test("nobody with a problem is good news; no attendance at all is something else", () => {
    const at = "/guruhlar?mark=not_admitted";
    const path = "/api/groups/exam?mark=not_admitted&page=1&page_size=200";
    const { unmount } = open({ [path]: studentPage([], { not_admitted: 0, impossible: 0, pace: 0 }) }, at);
    expect(screen.getByRole("heading", { name: "Hammaning soati yetarli" })).toBeInTheDocument();
    unmount();

    open({ [path]: studentPage([], null), "/api/groups/exam?page=1&page_size=1": studentPage([], null) }, at, "admin");
    expect(screen.getByRole("heading", { name: "Davomat yuklanmagan" })).toBeInTheDocument();
    expect(figures().slice(2)).toEqual(["—Imtihonga qo'yilmaydi", "—Xavf ostida"]);
  });
});

describe("one group", () => {
  const open = (detail: Schema<"GroupDetail"> | null, id = "25") =>
    renderApp(
      <Routes>
        <Route path="guruhlar/:id" element={<GroupPage />} />
      </Routes>,
      { at: `/guruhlar/${id}`, data: { [`/api/groups/${id}`]: detail ?? undefined } },
    );
  const good = student({
    id: 3,
    full_name: "Aliyeva Nozima Shavkat qizi",
    mark: "good",
    ...hours(98.5, 104),
  });
  const hopeless = student({
    id: 4,
    full_name: "Xolmatov Kamron Azizbek o'g'li",
    mark: "impossible",
    ...hours(10, 104),
  });

  test("shows how far it has got and everybody with the hours, the fewest first", async () => {
    open({ group: group(), students: [good, hopeless], limits });
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("TIK-03 Tikuvchilik");
    const list = () => within(screen.getByRole("list", { name: "O'quvchilar" }));
    const rows = () => list().getAllByRole("listitem").map((row) => row.textContent);
    expect(rows()).toEqual([
      "Xolmatov Kamron Azizbek o'g'li10 soatQolgan 16 soatga kelsa ham 26 soat bo'ladi.",
      "Aliyeva Nozima Shavkat qizi98,5 soat",
    ]);
    expect(screen.getByText("endi ulgurmaydi")).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Saralash" }), "name");
    expect(rows()[0]).toMatch(/^Aliyeva/);
  });

  test("the wide table: the share is that of the lessons held so far, and the mark stands at the hours of the exam", () => {
    showWideLayout();
    open({ group: group(), students: [good, hopeless], limits });
    const [, , row] = within(screen.getByRole("table", { name: "O'quvchilar" })).getAllByRole("row");
    // 98,5 of 104 hours, not of 120
    expect([...(row?.children ?? [])].map((cell) => cell.textContent)).toEqual([
      "Aliyeva Nozima Shavkat qizi",
      "98,5 soat",
      "",
      "94,7%",
      "",
    ]);
    const bar = [...(row?.querySelectorAll<HTMLElement>("[style]") ?? [])].map(({ style }) => style.width || style.left);
    expect(bar.map((place) => Math.round(parseFloat(place)))).toEqual([95, 82, 50]); // can reach, has, needs
  });

  test("without attendance nobody has zero hours: they are not known", () => {
    open({ group: group(SILENT), students: [student(UNKNOWN)], limits });
    const tile = screen.getByText("O'tilgan soat").parentElement?.parentElement;
    expect(tile).toHaveTextContent(/^O'tilgan soat—6 kun qoldi$/); // not "0 / 120 soat"
    expect(screen.getByText("Davomat yuklanmaguncha kim imtihonga qo'yilishini aytib bo'lmaydi.")).toBeInTheDocument();
    expect(screen.getByRole("listitem")).toHaveTextContent(/^Olimov Sirojiddin G'ayrat o'g'li—$/);
  });

  test("a wrong address leads back to the list", () => {
    open(null, "abc");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Bunday guruh topilmadi");
    expect(screen.getByRole("link", { name: "Guruhlar ro'yxati" })).toHaveAttribute("href", "/guruhlar");
  });
});
