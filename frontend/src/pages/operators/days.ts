import { addDays, type Day, daysBetween } from "@/lib/dates";

/**
 * Days of the chart: those of the period, but at least a week and at most a month. One bar alone cannot be compared
 * with anything, and ninety of them do not fit on a phone.
 */
export function chartDays({ from, to }: { from: Day; to: Day }): { from: Day; to: Day } {
  const days = Math.min(Math.max(daysBetween(from, to) + 1, 7), 31);
  return { from: addDays(to, 1 - days), to };
}
