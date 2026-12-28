/** What a document of the history is about, in the words of the panel and not of its file name. */
import type { Meta } from "@/api/meta";
import type { Report } from "@/api/reports";
import { t } from "@/i18n";
import { formatMonth } from "@/lib/calendar";
import type { Day } from "@/lib/dates";
import { UNKNOWN_ID } from "@/lib/filters";
import { formatDayWithWeekday, formatPeriod } from "@/lib/format";

/** Parts of an order that leave something out. A document with any of them must not pass for the whole centre. */
const NARROWING = [
  "course_id", "district_id", "source_id", "operator_id", "q", // every list
  "status", "neglected", "duplicates", "in_voucher", "unrecognized", "by", // of leads
  "result", "rule", // of the comparison with the voucher system
];

/** "barcha tumanlar", "Yashnobod", "3 ta tuman" */
function nameDistricts(ids: unknown, meta: Meta | undefined): string {
  if (!Array.isArray(ids) || ids.length === 0) return t("reports.all_districts");
  if (ids.length === 1 && ids[0] === UNKNOWN_ID) return t("reports.unknown_district");
  const name = ids.length === 1 ? meta?.districts.find(({ id }) => id === ids[0])?.name : undefined;
  return name ?? t("reports.districts", { count: ids.length });
}

/** "14–20-dekabr, filtr bilan", "Noyabr, Yashnobod", "21-dekabr, dushanba" */
export function describeReport({ kind, first_day, last_day, params }: Report, meta: Meta | undefined, now: Day): string {
  // Only the comparison of the "Kursga yozilganlar" sheet is about no days at all.
  if (first_day === null || last_day === null) return withFilter(t("reports.enrolled"), params);
  if (kind === "tabel_docx") return `${formatMonth(first_day, now)}, ${nameDistricts(params.district_id, meta)}`;
  if (kind === "daily_pdf") return formatDayWithWeekday(first_day);
  return withFilter(formatPeriod(first_day, last_day), params);
}

const withFilter = (text: string, params: Report["params"]) =>
  NARROWING.some((name) => name in params) ? `${text}, ${t("reports.filtered")}` : text;
