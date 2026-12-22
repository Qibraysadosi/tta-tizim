/**
 * Filters of the panel and their form in the address bar.
 *
 *   ?period=this_week&course_id=3&course_id=7&operator_id=0
 *   ?period=custom&from=2026-12-01&to=2026-12-15
 *
 * A named period is stored by name, so a saved link to "7 kun" keeps moving with the calendar. The API always
 * gets exact days: see `toQueryString`.
 */
import { addDays, type Day, isDay, monthStart, weekStart } from "./dates";

export const PERIODS = [
  "today",
  "yesterday",
  "this_week",
  "last_week",
  "this_month",
  "last_month",
  "7d",
  "30d",
  "90d",
  "custom",
] as const;

export type Period = (typeof PERIODS)[number];

/** Periods that move with the calendar. */
type NamedPeriod = Exclude<Period, "custom">;

/** A week back from today: full on a Monday morning too, unlike "this week". */
export const DEFAULT_PERIOD: NamedPeriod = "7d";

export const FILTER_FIELDS = ["course", "district", "source", "operator"] as const;

export type FilterField = (typeof FILTER_FIELDS)[number];

/** Selects the rows whose course, district or operator was not recognised. The source is always known. */
export const UNKNOWN_ID = 0;

export interface Filters {
  period: Period;
  from: Day;
  to: Day;
  /** Chosen ids per field; an empty list means "no restriction". */
  ids: Record<FilterField, readonly number[]>;
}

/** Days of a named period. The current week and month end today: days to come have no data. */
export function periodRange(period: NamedPeriod, now: Day): { from: Day; to: Day } {
  switch (period) {
    case "today":
      return { from: now, to: now };
    case "yesterday":
      return { from: addDays(now, -1), to: addDays(now, -1) };
    case "this_week":
      return { from: weekStart(now), to: now };
    case "last_week": {
      const start = addDays(weekStart(now), -7);
      return { from: start, to: addDays(start, 6) };
    }
    case "this_month":
      return { from: monthStart(now), to: now };
    case "last_month": {
      const end = addDays(monthStart(now), -1);
      return { from: monthStart(end), to: end };
    }
    case "7d":
      return { from: addDays(now, -6), to: now };
    case "30d":
      return { from: addDays(now, -29), to: now };
    case "90d":
      return { from: addDays(now, -89), to: now };
  }
}

const isNamedPeriod = (value: string | null): value is NamedPeriod =>
  value !== "custom" && PERIODS.some((period) => period === value);

const sorted = (ids: readonly number[]) => [...new Set(ids)].sort((a, b) => a - b);

function readIds(params: URLSearchParams, field: FilterField): number[] {
  const ids = params.getAll(`${field}_id`).filter((text) => /^\d{1,9}$/.test(text)).map(Number);
  return sorted(field === "source" ? ids.filter((id) => id !== UNKNOWN_ID) : ids);
}

/** Reads the address bar. Anything unusable is ignored: a mistyped link must still open the page. */
export function parseFilters(params: URLSearchParams, now: Day): Filters {
  const ids: Filters["ids"] = {
    course: readIds(params, "course"),
    district: readIds(params, "district"),
    source: readIds(params, "source"),
    operator: readIds(params, "operator"),
  };
  const from = params.get("from") ?? "";
  const to = params.get("to") ?? "";
  const name = params.get("period");
  if (isNamedPeriod(name)) return { period: name, ...periodRange(name, now), ids };
  if (isDay(from) && isDay(to)) {
    return { period: "custom", ...(from <= to ? { from, to } : { from: to, to: from }), ids };
  }
  return { period: DEFAULT_PERIOD, ...periodRange(DEFAULT_PERIOD, now), ids };
}

const FILTER_PARAMS = new Set(["period", "from", "to", ...FILTER_FIELDS.map((field) => `${field}_id`)]);

/** Only the filter part of an address: what a link to another page has to keep. */
export function keepFilterParams(params: URLSearchParams): URLSearchParams {
  return new URLSearchParams([...params].filter(([name]) => FILTER_PARAMS.has(name)));
}

/** Always in the same order, whatever order the boxes were ticked in. */
function appendIds(params: URLSearchParams, ids: Filters["ids"], wanted: readonly FilterField[] = FILTER_FIELDS): void {
  for (const field of FILTER_FIELDS.filter((one) => wanted.includes(one))) {
    for (const id of sorted(ids[field])) params.append(`${field}_id`, String(id));
  }
}

/** The filters as address parameters; defaults are left out to keep links short. */
export function toUrlParams({ period, from, to, ids }: Filters): URLSearchParams {
  const params = new URLSearchParams();
  if (period !== DEFAULT_PERIOD) params.set("period", period);
  if (period === "custom") {
    params.set("from", from);
    params.set("to", to);
  }
  appendIds(params, ids);
  return params;
}

/**
 * The filters as API parameters. The same choice always gives the same text, so it can be a cache key.
 * `fields` are the filters that the page shows: a choice made on another page must not narrow figures unseen.
 */
export function toQueryString({ from, to, ids }: Filters, fields: readonly FilterField[]): string {
  const params = new URLSearchParams({ from, to });
  appendIds(params, ids, fields);
  return params.toString();
}

/** How many fields besides the period restrict the data. */
export function countActive(filters: Filters, fields: readonly FilterField[]): number {
  return fields.filter((field) => filters.ids[field].length > 0).length;
}

export const NO_IDS: Filters["ids"] = { course: [], district: [], source: [], operator: [] };
