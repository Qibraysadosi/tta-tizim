/** Somebody we look for in the voucher system: a lead or a row of the sheet «Kursga yozilganlar». */
import type { Schema } from "@/api/types";
import { t } from "@/i18n";
import { EMPTY } from "@/lib/format";

export type MatchRow = Schema<"MatchRow">;

export const nameOf = ({ full_name, raw_name }: Pick<MatchRow, "full_name" | "raw_name">) =>
  full_name ?? (raw_name || t("match.no_name"));

export const coursesOf = ({ courses, raw_course }: Pick<MatchRow, "courses" | "raw_course">) =>
  courses.map(({ name }) => name).join(", ") || raw_course || EMPTY;
