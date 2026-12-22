/** Which month the sheet is for. A month is written "2026-12", in the address too. */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/api/client";
import type { Schema } from "@/api/types";
import { formatMonth, recentMonths } from "@/lib/calendar";
import { type Day, isDay } from "@/lib/dates";

export type Month = string;

const EARLIEST: Month = "2000-01";

export const monthOf = (day: Day): Month => day.slice(0, 7);

/** "Dekabr", "2025-yil dekabr" */
export const nameOf = (month: Month, now: Day): string => formatMonth(`${month}-01`, now);

/** The last twelve months, newest first. */
const lastYear = (now: Day): Month[] => recentMonths(now, 12).map(({ from }) => monthOf(from));

/** The month in the address; null when there is none, or when it is no month that has begun. */
export function readMonth(params: URLSearchParams, now: Day): Month | null {
  const month = params.get("month") ?? "";
  return isDay(`${month}-01`) && month >= EARLIEST && month <= monthOf(now) ? month : null;
}

/** The last twelve months, and an older one if the address names it: a saved link has to go on working. */
export function monthOptions(now: Day, chosen: Month | null): { value: Month; label: string }[] {
  const months = lastYear(now);
  if (chosen !== null && !months.includes(chosen)) months.push(chosen);
  return months.map((value) => ({ value, label: nameOf(value, now) }));
}

/** The month an answer is about. While the next one loads, this is still the one before. */
export const monthIn = ({ year, month }: Pick<Schema<"Tabel">, "year" | "month">): Month =>
  `${year}-${String(month).padStart(2, "0")}`;

/** Year and month as the API takes them. */
export const partsOf = (month: Month) => ({ year: Number(month.slice(0, 4)), month: Number(month.slice(5)) });

export function sheetPath(month: Month, districts: readonly number[]): string {
  const { year, month: number } = partsOf(month);
  const params = new URLSearchParams({ year: String(year), month: String(number) });
  for (const id of districts) params.append("district_id", String(id));
  return `/api/tabel?${params.toString()}`;
}

/**
 * Where to begin when the address names no month: this one, or the latest before it with any attendance, because in
 * its first days a month is still empty. The API does not tell which months have attendance, so they are asked for one
 * after the other; nearly always the first or the second has some.
 */
export function useStartMonth(now: Day, isNeeded: boolean) {
  const queryClient = useQueryClient();
  const [thisMonth = "", ...earlier] = lastYear(now);
  return useQuery({
    queryKey: ["tabel-start", thisMonth],
    enabled: isNeeded,
    queryFn: async ({ signal }) => {
      for (const month of [thisMonth, ...earlier]) {
        const path = sheetPath(month, []);
        const sheet = await queryClient.query({
          queryKey: [path],
          queryFn: () => api.get<Schema<"Tabel">>(path, signal),
        });
        if (sheet.rows.length > 0) return month;
      }
      return thisMonth;
    },
  });
}
