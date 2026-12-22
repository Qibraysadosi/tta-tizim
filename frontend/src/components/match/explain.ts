/** The answer "is this person in the voucher system?" in words, for the table and for the card of a lead (TZ 4.6). */
import type { Schema } from "@/api/types";
import { t, tn } from "@/i18n";
import { formatPercent } from "@/lib/format";

export type Match = Schema<"MatchOut">;

export type MatchMark = "check" | "several" | "no_name";

/**
 * What stands in the column "Belgi", as in the Excel file (backend/app/services/exports/matching_xlsx.py). A flag may
 * be left over from an answer that does not hold any more, so `is_found` and `to_check` decide.
 */
export function marksOf({ is_found, to_check, flags }: Match): MatchMark[] {
  const marks: MatchMark[] = [];
  if (to_check) marks.push("check");
  if (is_found && flags.includes("bir_nechta_nomzod")) marks.push("several");
  if (flags.includes("ism_yoq")) marks.push("no_name");
  return marks;
}

/** Short name of a rule. The two forms of Q2 are one rule for the reader; the explanation tells them apart. */
export const ruleLabel = (rule: Schema<"MatchRule">) => rule.slice(0, 2);

/** One or two sentences: why "bor" or "yo'q", and what is not certain about it. */
export function explainMatch({ is_found, to_check, rule, similarity, others, reason }: Match): string[] {
  // Without a reason: the person found earlier is gone from the latest voucher list.
  if (!is_found || rule === null) return [t(`match.reason.${reason ?? "not_listed"}`)];
  const why = () => {
    if (rule === "Q1" && to_check) return t("match.why.Q1_similar", { similarity: formatPercent(similarity) });
    if (rule === "Q3" && to_check) return t("match.why.Q3_other_surname");
    return t(`match.why.${rule}`);
  };
  return others ? [why(), tn("match.others", others)] : [why()];
}
