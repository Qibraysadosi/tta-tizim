/** What the first figure of the home page is about, and which days its charts may show. */
import { t } from "@/i18n";
import { addDays, type Day, toTashkent } from "@/lib/dates";
import { formatDay } from "@/lib/format";

export interface DayCount {
  day: Day;
  count: number;
}

export interface FirstFigure {
  day: Day;
  /** null when no day is known at all. */
  count: number | null;
  isToday: boolean;
}

/**
 * Data comes with files, so in the morning today is often not loaded yet and its count is null. Then the latest day
 * with data is shown under its own name: a dash would tell the owner nothing.
 */
export function firstFigure(today: number | null, days: readonly DayCount[], now: Day): FirstFigure {
  const latest = today === null ? days.filter(({ count }) => count > 0).at(-1) : { day: now, count: today };
  return latest ? { ...latest, isToday: latest.day === now } : { day: now, count: null, isToday: true };
}

/**
 * Leads of today. The server gives null for a day without a single card, because the file may end before it. When the
 * data reaches into today (somebody was called today), there really was none: that is the news of the day.
 */
export const leadsToday = (count: number | null, asOf: string | null, now: Day): number | null =>
  count ?? (asOf !== null && toTashkent(new Date(asOf)).day >= now ? 0 : null);

/** The days after the first figure are unknown, not empty: a chart must not draw them as zero. */
export function knownDays<Item extends { day: Day }>(series: readonly Item[], figure: FirstFigure): Item[] {
  return figure.count === null ? [] : series.filter(({ day }) => day <= figure.day);
}

/** "Bugungi lidlar, 10:20 gacha": the day is named, and the time as well while the day is not over in the data. */
export function nameFigure(subject: "leads_of" | "work_of", figure: FirstFigure, asOf: string | null, now: Day): string {
  const { day, isToday } = figure;
  const which = isToday ? "today" : day === addDays(now, -1) ? "yesterday" : "day";
  const name = t(`home.${subject}.${which}`, { day: formatDay(day) });
  const latest = asOf === null ? null : toTashkent(new Date(asOf));
  return latest?.day === day ? t("home.until", { name, time: latest.time }) : name;
}
