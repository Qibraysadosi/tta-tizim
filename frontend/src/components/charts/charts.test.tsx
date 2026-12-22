import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";
import { formatPercent } from "@/lib/format";
import { renderApp } from "@/test-utils";
import { FunnelChart } from "./FunnelChart";
import { HorizontalBars } from "./HorizontalBars";
import { LineTrend } from "./LineTrend";
import { type ChartPoint, colourOf, summarize } from "./model";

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
    "— o'tdiVaucherboshidan ——",
  ]);
});
