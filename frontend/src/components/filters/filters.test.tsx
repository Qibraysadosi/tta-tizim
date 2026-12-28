/** What the filters show: names, dates, one chip for many choices, and what happens without an answer of /api/meta. */
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { User } from "@/api/auth";
import type { Meta } from "@/api/meta";
import { renderApp, showWideLayout } from "@/test-utils";
import { FilterBar } from "./FilterBar";

const named = (names: string[]) => names.map((name, index) => ({ id: index + 1, name, is_active: true }));

const meta: Meta = {
  organization: null,
  courses: named(["Buxgalteriya", "Massaj", "Marketing", "Mobilografiya"]),
  districts: [
    { id: 1, name: "Chilonzor", region: "Toshkent shahri", is_active: true },
    { id: 2, name: "Qibray", region: "Toshkent viloyati", is_active: true },
  ],
  sources: named(["Sayt"]),
  operators: named(["Dilnoza"]),
  first_day: "2026-07-01",
  last_day: "2026-12-22",
  has_work: true,
  freshness: [],
};

const show = (search = "", role: User["role"] = "rahbar") =>
  renderApp(<FilterBar />, { at: `/lidlar${search}`, role, data: { "/api/meta": meta } });

const buttons = () => screen.getAllByRole("button").map((button) => button.textContent);

beforeEach(() => vi.setSystemTime(new Date("2026-12-22T04:41:00Z")));
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("on a phone", () => {
  test("a named period shows its days, a custom one is its days", () => {
    const { unmount } = show("?period=30d");
    expect(screen.getByRole("button", { name: "30 kun 23-noy – 22-dek" })).toBeInTheDocument();
    unmount();
    show("?period=custom&from=2026-11-05&to=2026-11-20");
    expect(screen.getByRole("button", { name: "5–20-noyabr" })).toBeInTheDocument();
  });

  test("two choices are two chips, from three on one chip stands for all", async () => {
    const { router } = show("?course_id=1&course_id=2&course_id=3&district_id=1&district_id=2");
    expect(buttons()).toEqual(["7 kun 16–22-dek", "Kurs: 3 ta", "Chilonzor", "Qibray", "2"]);
    await userEvent.click(screen.getByRole("button", { name: "«Kurs: 3 ta» filtrini olib tashlash" }));
    expect(router.state.location.search).toBe("?district_id=1&district_id=2");
    await userEvent.click(screen.getByRole("button", { name: "«Qibray» filtrini olib tashlash" }));
    expect(router.state.location.search).toBe("?district_id=1");
  });

  test("one field is open at a time", async () => {
    show();
    await userEvent.click(screen.getByRole("button", { name: "Filtr" }));
    const sheet = within(screen.getByRole("dialog", { name: "Filtrlar" }));
    await userEvent.click(sheet.getByRole("button", { name: /^Kurs/ }));
    expect(sheet.getByRole("group", { name: "Kurs" })).toBeInTheDocument();
    await userEvent.click(sheet.getByRole("button", { name: /^Tuman/ }));
    expect(sheet.getByRole("group", { name: "Tuman" })).toBeInTheDocument();
    expect(sheet.queryByRole("group", { name: "Kurs" })).not.toBeInTheDocument();
    await userEvent.click(sheet.getByRole("button", { name: /^Tuman/ }));
    expect(sheet.queryByRole("group", { name: "Tuman" })).not.toBeInTheDocument();
  });
});

describe("on the wide layout", () => {
  beforeEach(showWideLayout);

  test("an operator, who sees only own leads, has no filter by operator", () => {
    const { unmount } = show();
    expect(buttons()).toEqual(["7 kun16–22-dekabr", "Kurs", "Tuman", "Manba", "Operator"]);
    unmount();
    show("", "operator");
    expect(buttons()).toEqual(["7 kun16–22-dekabr", "Kurs", "Tuman", "Manba"]);
  });

  test("one choice is named, several are counted", () => {
    show("?course_id=2&district_id=1&district_id=2");
    expect(buttons().slice(1, 3)).toEqual(["Massaj", "Tuman: 2 ta"]);
  });

  test("Esc closes a drop-down also after a click on a heading in it", async () => {
    show();
    const opener = screen.getByRole("button", { name: "Tuman" });
    await userEvent.click(opener);
    await userEvent.click(screen.getByText("Toshkent shahri"));
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(opener).toHaveFocus();
  });
});

test("without the names a filter can still be seen and removed, and the lists can be asked for again", async () => {
  showWideLayout();
  const answer = vi.fn(() => Promise.reject(new TypeError("Failed to fetch")));
  vi.stubGlobal("fetch", answer);
  renderApp(<FilterBar fields={["course"]} />, { at: "/lidlar?course_id=2" });
  await userEvent.click(screen.getByRole("button", { name: "Kurs: 1 ta" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Server javob bermadi.");

  vi.stubGlobal("fetch", () => Promise.resolve(Response.json(meta)));
  await userEvent.click(screen.getByRole("button", { name: "Qayta urinish" }));
  expect(await screen.findByRole("checkbox", { name: "Massaj" })).toBeChecked();
});
