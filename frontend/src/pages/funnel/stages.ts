/** What the numbers of the funnel say, apart from how they are drawn (docs/KORSATKICHLAR.md, «Voronka»). */
import type { Schema } from "@/api/types";
import { EMPTY } from "@/lib/format";

export type Stage = Schema<"FunnelStage">;
export type StageCode = Schema<"Stage">;

/** What the funnels of the comparison stand for; the last word of the filter parameters `course_id`, … */
export const GROUPINGS = ["course", "district", "source"] as const;
export type Grouping = (typeof GROUPINGS)[number];

/** Steps on which a lead can be lost. Who has not finished yet is still studying, so the last one is not among them. */
type LossStage = Exclude<StageCode, "lead" | "finished">;

export interface Loss {
  /** The stage that was not reached. */
  stage: LossStage;
  from: number;
  lost: number;
}

/** The step where most leads stopped; null when nobody was lost or nothing is known. */
export function biggestLoss(stages: readonly Stage[]): Loss | null {
  let biggest: Loss | null = null;
  for (const [index, { stage, count }] of stages.entries()) {
    const from = stages[index - 1]?.count ?? null;
    if (stage === "lead" || stage === "finished" || count === null || from === null) continue;
    const lost = from - count;
    if (lost > (biggest?.lost ?? 0)) biggest = { stage, from, lost };
  }
  return biggest;
}

/**
 * Whole percents: enough to compare rows, and easier to run down with the eye. As in `formatPercent`, rounding never
 * hides an exception: 199 of 200 is "99%", 1 of 1 000 is "<1%".
 */
export function wholePercent(share: number | null): string {
  if (share === null) return EMPTY;
  const percent = Math.round(share * 100);
  if (percent === 0 && share > 0) return "<1%";
  return `${percent === 100 && share < 1 ? 99 : percent}%`;
}
