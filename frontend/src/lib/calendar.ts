/**
 * Days, weeks and months to choose from: what a document is made for. Newest first; the first one is still going on, so
 * it ends today.
 */
import { type MessageKey, t } from "@/i18n";
import { addDays, type Day, monthStart, weekday, weekStart } from "./dates";
import { formatDay, formatDayWithWeekday, formatPeriod } from "./format";

/** Days from the first to the last, both included. */
export interface Span {
  from: Day;
  to: Day;
}

function spansBack(newest: Day, startBefore: (start: Day) => Day, count: number, now: Day): Span[] {
  const spans: Span[] = [];
  for (let from = newest, to = now; spans.length < count; to = addDays(from, -1), from = startBefore(from)) {
    spans.push({ from, to });
  }
  return spans;
}

export const recentDays = (now: Day, count: number): Span[] => spansBack(now, (day) => addDays(day, -1), count, now);

export const recentWeeks = (now: Day, count: number): Span[] =>
  spansBack(weekStart(now), (monday) => addDays(monday, -7), count, now);

export const recentMonths = (now: Day, count: number): Span[] =>
  spansBack(monthStart(now), (first) => monthStart(addDays(first, -1)), count, now);

/** What people call a day, a week or a month, and its dates when the name alone does not tell them. */
export interface SpanName {
  label: string;
  note?: string;
}

/** "Bugun" (22-dekabr, seshanba), "Kecha" (21-dekabr, dushanba), "20-dekabr" (yakshanba) */
export function nameDay({ from }: Span, now: Day): SpanName {
  if (from === now) return { label: t("period.today"), note: formatDayWithWeekday(from) };
  if (from === addDays(now, -1)) return { label: t("period.yesterday"), note: formatDayWithWeekday(from) };
  return { label: formatDay(from), note: t(`weekday.${weekday(from)}` as MessageKey) };
}

/** "Shu hafta" (21–22-dekabr), "O'tgan hafta" (14–20-dekabr), "7–13-dekabr" */
export function nameWeek({ from, to }: Span, now: Day): SpanName {
  const days = formatPeriod(from, to);
  if (from === weekStart(now)) return { label: t("period.this_week"), note: days };
  if (to === addDays(weekStart(now), -1)) return { label: t("period.last_week"), note: days };
  return { label: days };
}

/** "Shu oy" (1–22-dekabr), "Noyabr" */
export function nameMonth({ from, to }: Span, now: Day): SpanName {
  if (from === monthStart(now)) return { label: t("period.this_month"), note: formatPeriod(from, to) };
  return { label: formatMonth(from, now) };
}

/** "Dekabr"; a month of another year keeps the year: "2025-yil dekabr". `day` is any day of the month. */
export function formatMonth(day: Day, now: Day): string {
  const number = Number(day.slice(5, 7));
  const name = t(`month_name.${number}` as MessageKey);
  const year = day.slice(0, 4);
  if (year === now.slice(0, 4)) return name;
  // A language may need the month as it stands in a date, or as it stands alone
  return t("date.month_of_year", { year, month: t(`month.${number}` as MessageKey), name });
}
