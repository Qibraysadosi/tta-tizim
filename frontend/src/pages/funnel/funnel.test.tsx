import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { Schema } from "@/api/types";
import { renderApp, showWideLayout } from "@/test-utils";
import FunnelPage from "../FunnelPage";
import { biggestLoss, type Stage, type StageCode, wholePercent } from "./stages";

const CODES: readonly StageCode[] = ["lead", "processed", "keladi", "voucher", "studying", "finished"];

/** Six stages from their numbers; `direct` and `toCheck` only where they matter. */
function stagesOf(
  counts: readonly (number | null)[],
  { direct = {}, toCheck = null }: { direct?: Partial<Record<StageCode, number>>; toCheck?: number | null } = {},
): Stage[] {
  const [all = null] = counts;
  return CODES.map((stage, index) => {
    const count = counts[index] ?? null;
    const previous = counts[index - 1] ?? null;
    return {
      stage,
      count,
      direct: direct[stage] ?? count,
      step_share: count !== null && previous ? count / previous : null,
      total_share: count !== null && all ? count / all : null,
      to_check: stage === "voucher" ? toCheck : null,
    };
  });
}

describe("the step where most leads stopped", () => {
  test("is the one with the largest number of people, not with the worst share", () => {
    expect(biggestLoss(stagesOf([1000, 900, 300, 100, 80, 80]))).toEqual({ stage: "keladi", from: 900, lost: 600 });
  });

  test("whoever is still studying is not lost", () => {
    expect(biggestLoss(stagesOf([100, 95, 95, 95, 95, 5]))).toEqual({ stage: "processed", from: 100, lost: 5 });
    expect(biggestLoss(stagesOf([100, 100, 100, 100, 100, 0]))).toBeNull();
  });

  test("is looked for among the known stages when there is no voucher list", () => {
    expect(biggestLoss(stagesOf([317, 302, 101]))).toEqual({ stage: "keladi", from: 302, lost: 201 });
    expect(biggestLoss([])).toBeNull();
  });
});

test("whole percents never hide an exception", () => {
  expect([0, 0.001, 0.0049, 0.375, 0.996, 1, null].map(wholePercent)).toEqual(["0%", "<1%", "<1%", "38%", "99%", "100%", "—"]);
});

describe("the page", () => {
  beforeEach(() => vi.setSystemTime(new Date("2026-12-22T04:41:00Z")));
  afterEach(() => vi.useRealTimers());

  const meta: Schema<"Meta"> = {
    organization: null,
    courses: [{ id: 3, name: "Massaj", is_active: true }],
    districts: [],
    sources: [],
    operators: [],
    first_day: "2026-07-01",
    last_day: "2026-12-22",
    has_work: true,
    freshness: [],
  };
  const group = (
    id: number | null,
    name: string | null,
    counts: number[],
    direct?: Partial<Record<StageCode, number>>,
  ): Schema<"FunnelGroup"> => ({ id, name, region: null, stages: stagesOf(counts, { direct }) });
  const funnel = (stages: Stage[], groups: Schema<"FunnelGroup">[] = []): Schema<"Funnel"> => ({
    period: { first_day: "2026-12-16", last_day: "2026-12-22" },
    stages,
    groups,
  });
  const total = stagesOf([317, 314, 274, 255, 164, 99], { direct: { processed: 302, keladi: 101 }, toCheck: 130 });
  const WEEK = "from=2026-12-16&to=2026-12-22";

  const open = (answers: Record<string, Schema<"Funnel">>, at = "/voronka", first_day: string | null = "2026-07-01") =>
    renderApp(<FunnelPage />, { at, data: { "/api/meta": { ...meta, first_day }, ...answers } });

  test("the title is the answer, and the chart explains the numbers that look odd", () => {
    open({ [`/api/funnel?${WEEK}`]: funnel(total), [`/api/funnel?${WEEK}&group_by=course`]: funnel(total) });
    expect(
      screen.getByRole("heading", { name: "Vaucher tizimidagi 255 ta liddan 91 tasi hali o'qishni boshlamagan" }),
    ).toBeInTheDocument();
    const chart = screen.getByRole("list", { name: "Voronka bosqichlari" });
    expect(within(chart).getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "Lid317",
      "99,1% o'tdiIshlov berildi314Reaksiya yoki izohi bor: 302",
      "87,3% o'tdiKeladiboshidan 86,4%274«Keladi» belgisi bor: 101",
      "93,1% o'tdiVaucher tizimida borboshidan 80,4%255Shundan 130 tasini tekshirib ko'ring",
      "64,3% o'tdiO'qiyapti yoki tugatganboshidan 51,7%164",
      "65 tasi hozir o'qiyaptiTugatganboshidan 31,2%99",
    ]);
  });

  test("the doubtful ones are one tap away, with the same filters", () => {
    const query = "from=2026-12-22&to=2026-12-22&course_id=3";
    open(
      { [`/api/funnel?${query}`]: funnel(total), [`/api/funnel?${query}&group_by=district`]: funnel(total) },
      "/voronka?period=today&course_id=3",
    );
    expect(screen.getByRole("link", { name: "Shundan 130 tasini tekshirib ko'ring" })).toHaveAttribute(
      "href",
      "/vaucher?period=today&course_id=3&result=check",
    );
  });

  test("courses are compared in a table, and a row opens the funnel of that course by district", async () => {
    // 47 of 50 were found in the voucher system, but only 11 have the mark "keladi"
    const groups = [
      group(3, "Massaj", [50, 50, 48, 47, 41, 19], { processed: 45, keladi: 11 }),
      group(null, null, [11, 11, 5, 2, 1, 1]),
    ];
    const { router } = open({
      [`/api/funnel?${WEEK}`]: funnel(total),
      [`/api/funnel?${WEEK}&group_by=course`]: funnel(total, groups),
    });
    const table = screen.getByRole("table", { name: "Taqqoslash" });
    expect(within(table).getAllByRole("row").map((row) => [...row.children].map((cell) => cell.textContent))).toEqual([
      ["Kurs", "Lid", "Keladi", "Vaucher", "O'qiyapti"],
      ["Massaj", "50", "22%", "94%", "82%"],
      ["Tanilmagan kurs", "11", "45%", "18%", "9%"],
    ]);
    // A phone has no column for those who have finished: 82% are not all still studying
    expect(screen.getByText(/ «O'qiyapti» tugatganlar bilan birga sanalgan\. /)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Tanilmagan kurs" })).toHaveAttribute(
      "href",
      "/voronka?course_id=0&group_by=district",
    );
    await userEvent.click(screen.getByRole("link", { name: "Massaj" }));
    expect(router.state.location.search).toBe("?course_id=3&group_by=district");
  });

  test("another comparison goes to the address; a long list is shown in part", async () => {
    const districts = Array.from({ length: 14 }, (_, index) => group(index + 1, `Tuman ${index + 1}`, [20 - index]));
    const { router } = open({
      [`/api/funnel?${WEEK}`]: funnel(total),
      [`/api/funnel?${WEEK}&group_by=course`]: funnel(total, [group(3, "Massaj", [50])]),
      [`/api/funnel?${WEEK}&group_by=district`]: funnel(total, districts),
    });
    await userEvent.click(screen.getByRole("radio", { name: "Tuman" }));
    expect(router.state.location.search).toBe("?group_by=district");
    expect(screen.getAllByRole("row")).toHaveLength(1 + 8);
    await userEvent.click(screen.getByRole("button", { name: "Yana 6 ta tuman" }));
    expect(screen.getAllByRole("row")).toHaveLength(1 + 14);
  });

  test("without a voucher list the last stages are unknown, not empty", () => {
    const known = stagesOf([317, 302, 101]);
    open({ [`/api/funnel?${WEEK}`]: funnel(known), [`/api/funnel?${WEEK}&group_by=course`]: funnel(known) });
    const items = within(screen.getByRole("list", { name: "Voronka bosqichlari" })).getAllByRole("listitem");
    expect(items.slice(3).map((item) => item.textContent)).toEqual(["Vaucher tizimida bor—", "O'qiyapti yoki tugatgan—", "Tugatgan—"]);
    expect(
      screen.getByRole("heading", { name: "«Ishlov berildi» bosqichiga yetgan 302 ta liddan 201 tasi «keladi» bosqichiga yetmagan" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/^Vaucher ro'yxati yuklanmagan/)).toBeInTheDocument();
  });

  test("without the work of the operators their two stages are unknown, and nobody is said to be uncalled", () => {
    const stages = stagesOf([317, null, null, 255, 164, 99], { direct: { voucher: 255 } }).map((stage) =>
      stage.count === null ? { ...stage, direct: null } : stage,
    );
    const groups = [{ ...group(3, "Massaj", [50]), stages: stages.map((stage) => ({ ...stage })) }];
    open({ [`/api/funnel?${WEEK}`]: funnel(stages), [`/api/funnel?${WEEK}&group_by=course`]: funnel(stages, groups) });
    const items = within(screen.getByRole("list", { name: "Voronka bosqichlari" })).getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual([
      "Lid317",
      "Ishlov berildi—",
      "Keladi—",
      "Vaucher tizimida borboshidan 80,4%255", // what passed from an unknown stage cannot be told
      "64,3% o'tdiO'qiyapti yoki tugatganboshidan 51,7%164",
      "65 tasi hozir o'qiyaptiTugatganboshidan 31,2%99",
    ]);
    expect(
      screen.getByRole("heading", { name: "Vaucher tizimidagi 255 ta liddan 91 tasi hali o'qishni boshlamagan" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/^Muhokama guruhi tarixi yuklanmagan, shuning uchun/)).toBeInTheDocument();
    const [, row] = within(screen.getByRole("table", { name: "Taqqoslash" })).getAllByRole("row");
    expect([...(row?.children ?? [])].map((cell) => cell.textContent)).toEqual(["Massaj", "317", "—", "80%", "52%"]);
  });

  test("can be narrowed to the leads of one operator, the comparison too", () => {
    const query = `${WEEK}&operator_id=5`;
    showWideLayout(); // where every filter has a button of its own
    open(
      { [`/api/funnel?${query}`]: funnel(total), [`/api/funnel?${query}&group_by=course`]: funnel(total) },
      "/voronka?operator_id=5",
    );
    expect(screen.getByRole("list", { name: "Voronka bosqichlari" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Operator/ })).toBeInTheDocument();
  });

  test("an empty period says what to do: change the filters, or load the leads first", async () => {
    const query = `${WEEK}&course_id=3`;
    const { router, unmount } = open(
      { [`/api/funnel?${query}`]: funnel(stagesOf([0, 0, 0, 0, 0, 0])), [`/api/funnel?${query}&group_by=district`]: funnel([]) },
      "/voronka?course_id=3",
    );
    await userEvent.click(screen.getByRole("button", { name: "Filtrlarni tozalash" }));
    expect(router.state.location.search).toBe("");
    unmount();

    open({ [`/api/funnel?${WEEK}`]: funnel([]), [`/api/funnel?${WEEK}&group_by=course`]: funnel([]) }, "/voronka", null);
    expect(screen.getByRole("heading", { name: "Hali lid yo'q" })).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });
});
