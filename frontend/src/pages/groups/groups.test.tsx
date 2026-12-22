import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { Schema } from "@/api/types";
import { renderApp } from "@/test-utils";
import GroupsPage from "../GroupsPage";
import GroupPage from "./GroupPage";
import { describeEnd, describeShortage, type Group, type Limits, type Mark, type Student } from "./hours";
import { readList, readMarks } from "./lists";

beforeEach(() => vi.setSystemTime(new Date("2026-12-22T04:41:00Z")));
afterEach(() => vi.useRealTimers());

const limits: Limits = { group_hours: 120, min_attendance_hours: 60, recent_days: 30 };

const student = (patch: Partial<Student> = {}): Student => ({
  id: 875,
  full_name: "Olimov Sirojiddin G'ayrat o'g'li",
  group: { id: 27, code: "SMM-03" },
  course: { id: 6, name: "SMM" },
  attended_hours: 52,
  held_hours: 120,
  last_lesson_on: "2026-12-21",
  mark: "not_admitted",
  ...patch,
});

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
  const reason = (mark: Mark | null, attended_hours: number, held_hours: number) =>
    describeShortage(student({ mark, attended_hours, held_hours }), limits);

  test("in words and numbers", () => {
    expect(reason("not_admitted", 52, 120)).toBe("60 soat kerak edi, 8 soat yetmadi.");
    expect(reason("impossible", 36, 100)).toBe("Qolgan 20 soatga kelsa ham 56 soat bo'ladi.");
    expect(reason("pace", 12, 28)).toBe("Shu sur'atda 51,4 soat bo'ladi, yana 48 soat kerak.");
    expect(reason("pace", 0, 4)).toBe("Shu sur'atda 0 soat bo'ladi, yana 60 soat kerak.");
    expect(reason("good", 80, 104)).toBeNull();
    expect(reason(null, 0, 104)).toBeNull();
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
  expect(read("mark=not_admitted")).toEqual(["not_admitted", ["not_admitted"]]);
  expect(read("mark=pace")).toEqual(["at_risk", ["pace"]]);
  expect(read("mark=pace&mark=impossible")).toEqual(["at_risk", ["impossible", "pace"]]);
  expect(read("mark=boshqa")).toEqual(["active", []]);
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
    freshness: [{ kind: "attendance", last_import_at: "2026-12-22T04:00:00Z", is_stale: false, limit_days: 7 }],
  };
  const groupPage = (items: Group[], total = items.length): Schema<"GroupPage"> => ({
    items,
    total,
    page: 1,
    page_size: 200,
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
  /** What the page always asks, whichever list is open. */
  const NUMBERS = {
    "/api/meta": meta,
    "/api/groups?progress=active&page=1&page_size=200": groupPage([group()], 10),
    "/api/groups?progress=finished&page=1&page_size=200": groupPage([group()], 30),
    "/api/groups/exam?page=1&page_size=1": studentPage([student()]),
    "/api/groups/exam?all_groups=true&page=1&page_size=1": studentPage([student()], { ...counts, impossible: 11 }),
  };
  const open = (answers: Record<string, unknown>, at = "/guruhlar", role: "rahbar" | "admin" = "rahbar") =>
    renderApp(<GroupsPage />, { at, role, data: { ...NUMBERS, ...answers } });
  const figures = () => screen.getAllByRole("radio").map((radio) => radio.closest("label")?.textContent);

  test("starts with the groups that are studying now, the last lessons first, and the numbers of all four lists", () => {
    const unknown = group({ id: 26, code: "BUX-06", course: null, held_hours: 4, average_attendance: null, problems: null });
    open({ "/api/groups?progress=active&page=1&page_size=200": groupPage([unknown, group()], 10) });
    expect(figures()).toEqual(["10O'qiyotgan guruhlar", "30Tugagan guruhlar", "27Imtihonga qo'yilmaydi", "30Xavf ostida"]);
    const rows = within(screen.getByRole("list", { name: "O'qiyotgan guruhlar" })).getAllByRole("listitem");
    expect(rows[0]).toHaveTextContent(/^TIK-03 Tikuvchilik2 ta xavf ostida.*6 kun qoldi104 \/ 120 soat$/);
    expect(rows[1]).toHaveTextContent(/^BUX-06 kursi tanilmagan.*davomat yuklanmagan.*$/);
    expect(within(rows[0] as HTMLElement).getByRole("link")).toHaveAttribute("href", "/guruhlar/25");
    // Neither a period nor anything else that has no effect here
    expect(within(screen.getByRole("group", { name: "Filtrlar" })).getAllByRole("button")).toHaveLength(1);
  });

  test("a tap on a figure opens its list: who, in which group, and why", async () => {
    const { router } = open({
      "/api/groups/exam?mark=not_admitted&page=1&page_size=200": studentPage([
        student(),
        student({ id: 1005, full_name: "Usmonova Oydin Alisher qizi", attended_hours: 36 }),
        student({
          id: 717,
          full_name: "Davlatov Ravshan Mirzo o'g'li",
          group: { id: 29, code: "BUX-04" },
          course: null,
          attended_hours: 44,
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

  test("those at risk can be narrowed to the hopeless ones and widened to old groups", async () => {
    const hopeless = student({ mark: "impossible", attended_hours: 36, held_hours: 104 });
    const slow = student({ id: 2, group: { id: 31, code: "SMM-04" }, mark: "pace", attended_hours: 12, held_hours: 28 });
    const exam = (own: string) => `/api/groups/exam?${own}&page=1&page_size=200`;
    const { router } = open(
      {
        [exam("mark=impossible&mark=pace")]: studentPage([slow, hopeless]),
        [exam("mark=impossible")]: studentPage([hopeless]),
        [exam("mark=impossible&all_groups=true")]: studentPage([hopeless], { ...counts, impossible: 11 }),
      },
      "/guruhlar?mark=impossible&mark=pace",
    );
    // The API sends the newest group first; the one that ends first needs somebody first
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
    attended_hours: 98.5,
    held_hours: 104,
  });
  const hopeless = student({
    id: 4,
    full_name: "Xolmatov Kamron Azizbek o'g'li",
    mark: "impossible",
    attended_hours: 10,
    held_hours: 104,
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

  test("without attendance nobody has zero hours: they are not known", () => {
    const unknown = student({ mark: null, attended_hours: 0, held_hours: 0, last_lesson_on: null });
    const silent = group({ held_hours: 0, average_attendance: null, problems: null, last_lesson_on: null });
    open({ group: silent, students: [unknown], limits });
    expect(screen.getByText("Davomat yuklanmaguncha kim imtihonga qo'yilishini aytib bo'lmaydi.")).toBeInTheDocument();
    expect(screen.getByRole("listitem")).toHaveTextContent(/^Olimov Sirojiddin G'ayrat o'g'li—$/);
  });

  test("a wrong address leads back to the list", () => {
    open(null, "abc");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Bunday guruh topilmadi");
    expect(screen.getByRole("link", { name: "Guruhlar ro'yxati" })).toHaveAttribute("href", "/guruhlar");
  });
});
