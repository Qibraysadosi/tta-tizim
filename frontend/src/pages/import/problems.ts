/** Rows of a file that something was wrong with, put together by reason: a list of 500 lines helps nobody. */
import type { ImportKind } from "@/api/meta";
import type { Schema } from "@/api/types";
import { hasMessage, t } from "@/i18n";
import { groupDigits } from "@/lib/digits";

export type RowProblem = Schema<"ImportRowError">;

export interface ProblemGroup {
  key: string;
  text: string;
  /** Sheet or chat, when the file has several. */
  place: string | null;
  /** true: the row is not in the database; false: it is, only this value is missing; null: that depends. */
  isRefused: boolean | null;
  /** "5", "12–15", "7 (01.12.2026)". */
  rows: string[];
}

/** The last column of the tables of codes in docs/IMPORT.md. */
const REFUSED = new Set([
  "no_name_and_phone",
  "no_name",
  "only_name",
  "name_shortened",
  "no_group",
  "student_ambiguous",
  "student_repeated",
  "number_of_another",
  "sheet_copied",
  "month_unknown",
  "days_missing",
  "telegram_bad_message",
  "campaign_missing",
  "day_invalid",
  "row_not_daily",
  "spend_invalid",
  "currency_conflict",
]);
const ACCEPTED = new Set([
  "phone_invalid",
  "name_unreadable",
  "similar_student",
  "only_absences",
  "same_days_twice",
  "currency_invalid",
  "number_invalid",
]);

function isRefused(code: string, kind: ImportKind): boolean | null {
  if (REFUSED.has(code)) return true;
  if (ACCEPTED.has(code)) return false;
  // In a list of people a wrong date only leaves its place empty; in attendance it may cost the row or the column.
  return code === "date_invalid" && kind !== "attendance" ? false : null;
}

const text = (value: unknown): string => (typeof value === "string" || typeof value === "number" ? String(value) : "");

/** Columns that the code itself names already: "Sanani o'qib bo'lmadi" of a day needs no "kun". */
const NAMED_BY_CODE = new Set([
  "name",
  "phone",
  "day",
  "hours",
  "group",
  "application_no",
  "campaign",
  "spend",
  "currency",
]);

function describe({ code, column }: RowProblem): string {
  const key = `import.row.${code}`;
  const reason = hasMessage(key) ? t(key) : t("import.row.other", { code });
  const field = `import.row_field.${column ?? ""}`;
  return column && !NAMED_BY_CODE.has(column) && hasMessage(field) ? `${reason}: ${t(field)}` : reason;
}

/** Runs of neighbours become one entry: 5, 6, 7, 9 -> "5–7", "9". */
function rowList(problems: readonly RowProblem[]): string[] {
  const days = problems.some(({ params }) => text(params.day));
  const rows = problems.flatMap(({ row }) => (row === null ? [] : [row])).sort((a, b) => a - b);
  if (days) {
    return problems.flatMap(({ row, params }) => {
      const day = text(params.day);
      if (row === null) return day ? [day] : [];
      return [day ? `${groupDigits(row)} (${day})` : groupDigits(row)];
    });
  }
  const runs: [number, number][] = [];
  for (const row of rows) {
    const last = runs.at(-1);
    if (last && row <= last[1] + 1) last[1] = Math.max(last[1], row);
    else runs.push([row, row]);
  }
  return runs.map(([from, to]) => (from === to ? groupDigits(from) : `${groupDigits(from)}–${groupDigits(to)}`));
}

export function groupProblems(problems: readonly RowProblem[], kind: ImportKind): ProblemGroup[] {
  const groups = new Map<string, RowProblem[]>();
  for (const problem of problems) {
    const key = [problem.code, problem.column ?? "", text(problem.params.sheet), text(problem.params.chat)].join("\n");
    groups.set(key, [...(groups.get(key) ?? []), problem]);
  }
  return [...groups.entries()].flatMap(([key, group]) => {
    const [first] = group;
    if (!first) return [];
    const sheet = text(first.params.sheet);
    const chat = text(first.params.chat);
    return [
      {
        key,
        text: describe(first),
        place: sheet
          ? t("import.problems.sheet", { name: sheet })
          : chat
            ? t("import.problems.chat", { name: chat })
            : null,
        isRefused: isRefused(first.code, kind),
        rows: rowList(group),
      },
    ];
  });
}
