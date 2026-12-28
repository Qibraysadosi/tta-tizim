import { addDays, type Day, daysBetween } from "@/lib/dates";

/** Days of the chart: those of the period, but at least a week, because one bar alone cannot be compared with anything. */
export function chartDays({ from, to }: { from: Day; to: Day }): { from: Day; to: Day } {
  const days = Math.max(daysBetween(from, to) + 1, 7);
  return { from: addDays(to, 1 - days), to };
}
