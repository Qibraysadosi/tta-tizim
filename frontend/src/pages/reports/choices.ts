/** Days, weeks and months that a report can be made for, and the one people want most often. */
import {
  nameDay,
  nameMonth,
  nameWeek,
  recentDays,
  recentMonths,
  recentWeeks,
  type Span,
  type SpanName,
} from "@/lib/calendar";
import type { Day } from "@/lib/dates";

export const NEW_KINDS = ["daily_pdf", "weekly_xlsx", "monthly_xlsx"] as const;

export type NewKind = (typeof NEW_KINDS)[number];

export type Choice = Span & SpanName;

interface Unit {
  spans: (now: Day) => Span[];
  name: (span: Span, now: Day) => SpanName;
}

/** Two months of days, half a year of weeks, two years of months: older ones are hardly ever wanted. */
const UNITS: Record<NewKind, Unit> = {
  daily_pdf: { spans: (now) => recentDays(now, 60), name: nameDay },
  weekly_xlsx: { spans: (now) => recentWeeks(now, 26), name: nameWeek },
  monthly_xlsx: { spans: (now) => recentMonths(now, 24), name: nameMonth },
};

/** Newest first; nothing from before the first day with data. */
export function choicesFor(kind: NewKind, now: Day, firstDay: Day): Choice[] {
  const { spans, name } = UNITS[kind];
  return spans(now)
    .filter(({ to }) => to >= firstDay)
    .map((span) => ({ ...span, ...name(span, now) }));
}

/**
 * What the button makes without any choice: yesterday, last week, last month. The one that still goes on would give
 * half a picture. If the data ends earlier, the one it ends in: a report about days without data is empty.
 */
export function usualChoice(choices: readonly Choice[], lastDay: Day): Choice | undefined {
  return choices.find(({ from }, index) => index > 0 && from <= lastDay) ?? choices[0];
}
