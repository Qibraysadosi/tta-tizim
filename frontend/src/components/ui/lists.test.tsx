/** Tables with headings, compact tables, rows that open a window, and the figures that switch a list. */
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";
import type { Meta } from "@/api/meta";
import { renderApp, showWideLayout } from "@/test-utils";
import { CounterTabs } from "./CounterTabs";
import { type Column, DataTable } from "./DataTable";
import { Meter } from "./Meter";
import { PhoneLink } from "./PhoneLink";
import { NoRows } from "./states";

interface Student {
  name: string;
  group: string;
  hours: number;
  reason: string | null;
}

const students: Student[] = [
  { name: "Aliyev Vali", group: "SMM-03", hours: 52, reason: "8 soat yetmadi" },
  { name: "Karimova Lola", group: "SMM-03", hours: 36, reason: null },
  { name: "Olimov Anvar", group: "BUX-04", hours: 44, reason: "16 soat yetmadi" },
];

const columns: Column<Student>[] = [
  { key: "name", header: "O'quvchi", cell: (row) => row.name },
  { key: "hours", header: "Soati", align: "end", cell: (row) => row.hours, sortValue: (row) => row.hours, phone: "aside" },
  { key: "reason", header: "Sabab", cell: (row) => row.reason, phone: "full" },
  { key: "half", header: "Yarmi", cell: (row) => row.hours / 2, phone: "hidden" },
];

const table = (extra: Partial<Parameters<typeof DataTable<Student>>[0]> = {}) => (
  <DataTable caption="O'quvchilar" columns={columns} rows={students} rowKey={(row) => row.name} {...extra} />
);

const byGroup = { keyOf: (row: Student) => row.group, heading: (row: Student) => `Guruh ${row.group}` };

describe("DataTable", () => {
  test("puts rows under one heading per group, on both layouts", () => {
    const { unmount } = renderApp(table({ section: byGroup }));
    expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "Guruh SMM-03Aliyev Vali528 soat yetmadi",
      "Karimova Lola36",
      "Guruh BUX-04Olimov Anvar4416 soat yetmadi",
    ]);
    unmount();

    showWideLayout();
    renderApp(table({ section: byGroup }));
    expect(screen.getAllByRole("rowheader").map((heading) => heading.textContent)).toEqual(["Guruh SMM-03", "Guruh BUX-04"]);
    expect(screen.getAllByRole("row")).toHaveLength(1 + 2 + 3);
  });

  test("a compact table stays a table on a phone, without its hidden columns, and is sorted by its headers", async () => {
    renderApp(table({ isCompact: true }));
    expect(screen.getAllByRole("columnheader").map((header) => header.textContent)).toEqual(["O'quvchi", "Soati", "Sabab"]);
    await userEvent.click(screen.getByRole("button", { name: "Soati" }));
    expect(screen.getAllByRole("row").slice(1).map((row) => within(row).getAllByRole("cell")[0]?.textContent)).toEqual([
      "Aliyev Vali",
      "Olimov Anvar",
      "Karimova Lola",
    ]);
  });

  test("a row that opens a window leaves the list where it is", async () => {
    const { router } = renderApp(table({ rowLink: (row) => `?row=${row.hours}`, opensDialog: true }), { at: "/ro'yxat" });
    const keptPlace = vi.fn();
    router.subscribe(({ preventScrollReset }) => {
      keptPlace(preventScrollReset);
    });
    await userEvent.click(screen.getByRole("link", { name: /Karimova/ }));
    expect(router.state.location.search).toBe("?row=36");
    expect(keptPlace).toHaveBeenLastCalledWith(true);
  });
});

test("CounterTabs: a figure is also the switch of its list; an unknown one is a dash", async () => {
  const onChange = vi.fn();
  renderApp(
    <CounterTabs
      label="Natija"
      value="all"
      onChange={onChange}
      tabs={[
        { value: "all", label: "Jami", count: 1284 },
        { value: "found", label: "Bor", count: 0, mark: "success" },
        { value: "check", label: "Tekshirib ko'ring", count: null, mark: "warn" },
      ]}
    />,
  );
  const group = screen.getByRole("group", { name: "Natija" });
  expect(within(group).getAllByRole("radio").map((radio) => radio.closest("label")?.textContent)).toEqual([
    "1\u00a0284Jami",
    "0Bor",
    "—Tekshirib ko'ring",
  ]);
  expect(screen.getByRole("radio", { name: /Jami/ })).toBeChecked();
  await userEvent.click(screen.getByRole("radio", { name: /Bor/ }));
  expect(onChange).toHaveBeenCalledExactlyOnceWith("found");
});

test("Meter: value, what can still be reached and what is needed share one scale and never leave it", () => {
  const { container } = renderApp(<Meter value={36} max={120} reach={150} needed={60} />);
  const widths = [...container.querySelectorAll<HTMLElement>("[style]")].map(({ style }) => style.width || style.left);
  expect(widths).toEqual(["100%", "30%", "50%"]);
});

test("PhoneLink calls whole numbers only; what was written instead of a number can take several lines", () => {
  renderApp(
    <>
      <PhoneLink number="+998001234567" />
      <PhoneLink number="+998 00 *** ** 67" />
      <PhoneLink number="00 12 34 (akasi)" />
    </>,
  );
  expect(screen.getByText("+998\u00a000\u00a0***\u00a0**\u00a067", { normalizer: (text) => text })).toHaveClass("whitespace-nowrap");
  expect(screen.getByText("00 12 34 (akasi)")).not.toHaveClass("whitespace-nowrap");
  expect(screen.getAllByRole("link")).toHaveLength(1);
  expect(screen.getByRole("link")).toHaveAttribute("href", "tel:+998001234567");
  expect(screen.getByRole("link")).toHaveTextContent("+998 00 123 45 67");
});

describe("NoRows", () => {
  const meta = (patch: Partial<Meta>): Meta => ({
    organization: null,
    courses: [],
    districts: [],
    sources: [],
    operators: [],
    first_day: "2026-07-01",
    last_day: "2026-12-22",
    has_work: true,
    freshness: [{ kind: "sheet", last_import_at: "2026-12-20T05:00:00Z", data_until: null, as_of: null, is_stale: false, limit_days: 7 }],
    ...patch,
  });
  const show = (source: "telegram" | "sheet" | "work", patch: Partial<Meta> = {}) => {
    const { unmount } = renderApp(<NoRows source={source} onClear={() => undefined} />, {
      data: { "/api/meta": meta(patch) },
    });
    const title = screen.getByRole("heading").textContent;
    unmount();
    return title;
  };

  test("advises a longer period only where a period can be chosen", () => {
    const advice = (source: "telegram" | "sheet" | "attendance") => {
      const { unmount } = renderApp(<NoRows source={source} />, { data: { "/api/meta": meta({}) } });
      const text = screen.getByText(/tozalang/).textContent;
      unmount();
      return text;
    };
    expect(advice("telegram")).toBe("Davrni kengaytiring yoki filtrlarni tozalang.");
    expect(advice("sheet")).toBe("Filtrlarni o'zgartiring yoki tozalang.");
    expect(advice("attendance")).toBe("Filtrlarni o'zgartiring yoki tozalang.");
  });

  test("tells a list that the filters have emptied from data that never came", () => {
    expect(show("telegram")).toBe("Bu filtr bo'yicha hech narsa yo'q");
    expect(show("telegram", { first_day: null })).toBe("Hali lid yo'q");
    expect(show("sheet")).toBe("Bu filtr bo'yicha hech narsa yo'q");
    const never = [{ kind: "sheet" as const, last_import_at: null, data_until: null, as_of: null, is_stale: true, limit_days: 7 }];
    expect(show("sheet", { freshness: never })).toBe("Yozilganlar jadvali yuklanmagan");
    // The work of the operators comes with a file of its own, but the leads have to be there first
    expect(show("work")).toBe("Bu filtr bo'yicha hech narsa yo'q");
    expect(show("work", { has_work: false })).toBe("Operatorlar ishi hali yuklanmagan");
    expect(show("work", { has_work: false, first_day: null })).toBe("Hali lid yo'q");
  });
});
