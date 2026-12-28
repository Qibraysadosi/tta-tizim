/** Invented answers of the API for the tests of the home page. The day is 22 December 2026, 09:41 in Tashkent. */
import type { Schema } from "@/api/types";
import { addDays } from "@/lib/dates";

type Overview = Schema<"Overview">;

export const NOW = new Date("2026-12-22T04:41:00Z");

const count = (value: number | null, previous: number | null, previous_until: string | null = null) => ({
  value,
  previous,
  previous_until,
  change: null,
});

/** The data end today at 09:30, so everything is compared with the same time of another day. */
const [YESTERDAY, LAST_WEEK] = ["2026-12-21T04:30:00Z", "2026-12-15T04:30:00Z"];

/** 30 days: 40 leads each, 10 of them "keladi"; today only 9 so far. */
const series: Overview["series"] = Array.from({ length: 30 }, (_, index) => {
  const isToday = index === 29;
  return {
    day: addDays("2026-12-22", index - 29),
    leads: isToday ? 9 : 40,
    processed: isToday ? 5 : 39,
    keladi: isToday ? 2 : 10,
    in_voucher: isToday ? 4 : 20,
  };
});

export const overview: Overview = {
  period: { first_day: "2026-12-16", last_day: "2026-12-22" },
  previous_period: { first_day: "2026-12-09", last_day: "2026-12-15" },
  as_of: "2026-12-22T04:30:00Z",
  tiles: {
    today_leads: count(9, 11, YESTERDAY),
    week_keladi: count(12, 14, LAST_WEEK),
    leads: { ...count(249, 280, LAST_WEEK), persons: 240 },
    processed_share: { value: 0.96, previous: 0.975, previous_until: LAST_WEEK, change: -0.015 },
    neglected: { count: 7, hours: 3, as_of: "2026-12-22T04:30:00Z", unknown: 0 },
    voucher_coverage: {
      value: 0.5,
      previous: 0.5,
      previous_until: LAST_WEEK,
      change: 0,
      leads: 249,
      found: 124,
      to_check: 60,
      several: 21,
    },
    not_admitted: 27,
    cost_per_lead: {
      costs: [{ currency: "USD", spend: "123.40", value: "0.50", previous: null, change: null, per_keladi: "1.99" }],
      reason: null,
      first_day: "2026-12-16",
      last_day: "2026-12-22",
      gaps: [],
    },
  },
  statuses: { keladi: 62, oylayapti: 40, kotarmadi: 70, rad_etdi: 50, raqam_yoq: 17, none: 10 },
  work: null,
  series,
  alerts: [
    { code: "students_not_admitted", severity: "critical", count: 27, params: { groups: 9 }, target: "groups" },
    { code: "neglected_leads", severity: "warning", count: 7, params: { hours: 3 }, target: "leads" },
    { code: "import_stale", severity: "warning", count: null, params: { source: "voucher", days: 9 }, target: "import" },
  ],
};

const times = { average: 2_520, median: 720, p90: 5_400 };

/** The same home page for an operator: only his own work, no money, students or alerts. */
export const operatorOverview: Overview = {
  ...overview,
  tiles: {
    ...overview.tiles,
    processed_share: { value: null, previous: null, previous_until: LAST_WEEK, change: null },
    neglected: { count: null, hours: 3, as_of: "2026-12-22T04:30:00Z", unknown: 0 },
    not_admitted: null,
    cost_per_lead: null,
  },
  work: {
    today: count(5, 12, YESTERDAY),
    week_keladi: count(4, 6, LAST_WEEK),
    handled: { value: 47, previous: 58, previous_until: LAST_WEEK, change: -0.19 },
    period: {
      handled: 47,
      statuses: { keladi: 12, oylayapti: 10, kotarmadi: 9, rad_etdi: 12, raqam_yoq: 4, none: 0 },
      comments: 32,
      response: { leads: 44, calendar: times, working: times },
    },
    series: series.map(({ day }) => ({
      day,
      handled: 5,
      statuses: { keladi: 2, oylayapti: 1, kotarmadi: 1, rad_etdi: 1, raqam_yoq: 0, none: 0 },
    })),
  },
  alerts: [],
};

/** What every page asks first: enough of it for the home page. */
export const meta: Schema<"Meta"> = {
  organization: null,
  courses: [],
  districts: [],
  sources: [],
  operators: [],
  first_day: "2026-06-01",
  last_day: "2026-12-22",
  has_work: true,
  freshness: [],
};

/** Leads per course, as /api/funnel sends them; the other stages do not matter here. */
export const funnelGroups = (leads: readonly (readonly [id: number | null, name: string | null, leads: number])[]) =>
  leads.map(([id, name, value]) => ({
    id,
    name,
    region: null,
    stages: [{ stage: "lead" as const, count: value, direct: value, step_share: null, total_share: 1, to_check: null }],
  }));
