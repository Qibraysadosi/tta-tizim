import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";
import { addDays } from "@/lib/dates";
import { formatPercent } from "@/lib/format";
import { renderApp } from "@/test-utils";
import { FunnelChart } from "./FunnelChart";
import { HorizontalBars } from "./HorizontalBars";
import { LineTrend } from "./LineTrend";
import { type ChartPoint, colourOf, foldDays, summarize } from "./model";
import { valueOf } from "./plot-parts";
import { StackedBars } from "./StackedBars";

const points: ChartPoint[] = [
  { x: "2026-12-20", values: { leads: 38, share: 0.5 } },
  { x: "2026-12-21", values: { leads: null } },
  { x: "2026-12-22", values: { leads: 1284, share: 0.375 } },
];
const leads = { key: "leads", name: "Lidlar" };

describe("chart model", () => {
  test("a summary gives the newest, smallest and largest value of every series", () => {
    expect(summarize({ label: "Kunlik lidlar", series: [leads], points })).toBe(
      "Kunlik lidlar. Lidlar: oxirgisi 1\u00a0284, eng kami 38, eng ko'pi 1\u00a0284.",
    );
    expect(summarize({ label: "Ulush", series: [{ key: "share", name: "Keladi" }], points, format: formatPercent })).toBe(
      "Ulush. Keladi: oxirgisi 37,5%, eng kami 37,5%, eng ko'pi 50%.",
    );
    expect(summarize({ label: "Kunlik lidlar", series: [leads], points: [] })).toBe(
      "Kunlik lidlar. Bu davrda ma'lumot yo'q.",
    );
  });

  test("a plot gets zero as zero and «no data» as a gap", () => {
    const point = { x: "2026-12-21", values: { zero: 0, unknown: null } };
    expect(["zero", "unknown", "missing"].map((key) => valueOf(key)(point))).toEqual([0, null, null]);
  });

  test("colours: one series is the subject, several take the palette in order, own colours win", () => {
    const three = [leads, { key: "b", name: "B", colour: "var(--keladi)" }, { key: "c", name: "C" }];
    expect(colourOf([leads], 0)).toBe("var(--accent)");
    expect(three.map((_, index) => colourOf(three, index))).toEqual([
      "var(--series-1)",
      "var(--keladi)",
      "var(--series-3)",
    ]);
    const eight = Array.from({ length: 8 }, (_, index) => ({ key: String(index), name: "" }));
    expect(colourOf(eight, 7)).toBe("var(--series-other)");
  });
});

/** One lead a day up to 22 December, and no data at all in the first `unknown` days. */
const everyDay = (count: number, unknown = 0): ChartPoint[] =>
  Array.from({ length: count }, (_, index) => ({
    x: addDays("2026-12-22", index + 1 - count),
    values: { leads: index < unknown ? null : 1 },
  }));

describe("a long period", () => {
  const fold = (points: ChartPoint[], isSummable = true) => {
    const { step, points: folded } = foldDays({ label: "", series: [leads], points, isSummable });
    return [step, folded.length, folded.at(0), folded.at(-1)];
  };

  test("up to 45 days every day keeps its mark", () => {
    const days = everyDay(45);
    expect(fold(days)).toEqual(["day", 45, days.at(0), days.at(-1)]);
  });

  test("is added up by weeks that end with the newest day, so the last one is whole", () => {
    expect(fold(everyDay(90))).toEqual([
      "week",
      13,
      { x: "2026-09-24", to: "2026-09-29", values: { leads: 6 } },
      { x: "2026-12-16", to: "2026-12-22", values: { leads: 7 } },
    ]);
  });

  test("two years are added up by months", () => {
    expect(fold(everyDay(731))).toEqual([
      "month",
      25,
      { x: "2024-12-22", to: "2024-12-31", values: { leads: 10 } },
      { x: "2026-12-01", to: "2026-12-22", values: { leads: 22 } },
    ]);
  });

  test("a week without any data stays unknown; averages are never added up", () => {
    const [, , first, last] = fold(everyDay(70, 10));
    expect([first, last]).toMatchObject([{ values: { leads: null } }, { values: { leads: 7 } }]);
    expect(fold(everyDay(90), false)[0]).toBe("day");
  });

  test("the chart says what a bar stands for, and the table names the days", async () => {
    renderApp(<StackedBars label="Kunlik lidlar" series={[leads]} points={everyDay(90)} />);
    expect(screen.getByText("7 kunlik yig'indi")).toBeInTheDocument();
    expect(screen.getByRole("group", { name: /^Kunlik lidlar, 7 kunlik yig'indi\. Lidlar: oxirgisi 7/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Jadval" }));
    expect(within(screen.getByRole("table")).getAllByRole("row").at(-1)).toHaveTextContent("16–22-dekabr7");
  });
});

describe("LineTrend", () => {
  test("offers the same figures as a table; a day without data is a dash", async () => {
    renderApp(<LineTrend label="Kunlik lidlar" series={[leads]} points={points} />);
    expect(screen.getByRole("group", { name: /^Kunlik lidlar\. Lidlar: oxirgisi/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Jadval" }));
    const rows = within(screen.getByRole("table")).getAllByRole("row").slice(1);
    expect(rows.map((row) => row.textContent)).toEqual([
      "20-dekabr, yakshanba38",
      "21-dekabr, dushanba—",
      "22-dekabr, seshanba1\u00a0284",
    ]);
  });

  test("one or two days are figures, not a dot in an empty field", () => {
    renderApp(<LineTrend label="Kunlik lidlar" series={[leads]} points={points.slice(-1)} />);
    expect(within(screen.getByRole("table")).getAllByRole("row").at(-1)).toHaveTextContent("22-dekabr, seshanba1 284");
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  test("says so when there is nothing to draw", () => {
    renderApp(<LineTrend label="Kunlik lidlar" series={[leads]} points={[{ x: "2026-12-22", values: {} }]} />);
    expect(screen.getByText("Bu davrda ma'lumot yo'q.")).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});

test("HorizontalBars prints every value and its share of the sum", () => {
  renderApp(
    <HorizontalBars
      label="Kurslar"
      showShare
      items={[
        { key: 1, name: "Buxgalteriya", value: 1500, to: "/lidlar?course_id=1" },
        { key: 2, name: "Massaj", value: 500 },
        { key: 3, name: "Marketing", value: null },
      ]}
    />,
  );
  const items = within(screen.getByRole("list", { name: "Kurslar" })).getAllByRole("listitem");
  expect(items.map((item) => item.textContent)).toEqual(["Buxgalteriya1\u00a050075%", "Massaj50025%", "Marketing——"]);
  expect(items.map((item) => item.querySelector<HTMLElement>("[style]")?.style.width)).toEqual(["100%", "33.3333%", undefined]);
  expect(screen.getByRole("link")).toHaveAttribute("href", "/lidlar?course_id=1");
});

test("HorizontalBars: when a thing may be in several items, the shares are of the given total", () => {
  const items = [
    { key: "phone", name: "Telefoni yo'q", value: 3 },
    { key: "course", name: "Kursi yo'q", value: 2 },
  ];
  renderApp(<HorizontalBars label="Nuqsonlar" showShare total={8} items={items} />);
  expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual(["Telefoni yo'q337,5%", "Kursi yo'q225%"]);
});

test("FunnelChart shows what passed from stage to stage and what is left of the start", () => {
  renderApp(
    <FunnelChart
      label="Voronka"
      stages={[
        { key: "leads", name: "Lid", value: 1000 },
        { key: "handled", name: "Ishlov berildi", value: 800 },
        { key: "coming", name: "Keladi", value: 200, note: "belgisi bor: 150" },
        { key: "voucher", name: "Vaucher", value: null },
      ]}
    />,
  );
  expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
    "Lid1\u00a0000",
    "80% o'tdiIshlov berildi800",
    "25% o'tdiKeladiboshidan 20%200belgisi bor: 150",
    "Vaucher—",
  ]);
});
