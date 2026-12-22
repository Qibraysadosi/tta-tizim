/** Refused values of a section of the settings: 422 `settings_invalid` with a list of {field, code, params}. */
import { ApiError } from "@/api/errors";
import { hasMessage, t } from "@/i18n";
import { groupDigits } from "@/lib/digits";

export interface Problem {
  /** Path inside the section: "check_threshold", "layouts.0.source". */
  field: string;
  code: string;
  params: Readonly<Record<string, unknown>>;
}

const isProblem = (value: unknown): value is Problem =>
  typeof value === "object" && value !== null && "field" in value && "code" in value;

export function problemsOf(error: unknown): Problem[] {
  if (!(error instanceof ApiError) || error.code !== "settings_invalid") return [];
  const { problems } = error.params;
  return Array.isArray(problems) ? problems.filter(isProblem) : [];
}

/** Thresholds are stored as shares and shown as per cent: 0.85 -> "85". */
const PERCENT_FIELDS = new Set(["exact_threshold", "check_threshold"]);

export function problemText({ field, code, params }: Problem): string {
  const isPercent = PERCENT_FIELDS.has(field);
  const limits = Object.fromEntries(
    Object.entries(params).flatMap(([name, value]): [string, string][] => {
      if (typeof value === "string") return [[name, value]];
      return typeof value === "number" ? [[name, groupDigits(isPercent ? value * 100 : value, 2)]] : [];
    }),
  );
  const key = `settings.problem.${code}`;
  return hasMessage(key) ? t(key, limits) : t("settings.problem.other");
}

/** Section and field of the form -> text beside it. Words of a list are refused one by one: "name.3" is about "name". */
export const errorsByField = (section: string, problems: readonly Problem[]): Record<string, string> =>
  Object.fromEntries(
    problems.map((problem) => [`${section}.${problem.field.split(".")[0] ?? ""}`, problemText(problem)]),
  );
