/** Invented answers of the API for the tests of the operators pages. The day is 22 December 2026, 09:41 in Tashkent. */
import type { Schema } from "@/api/types";

type Row = Schema<"OperatorRow">;
type Work = Schema<"Work">;

export const NOW = new Date("2026-12-22T04:41:00Z");

export const meta: Schema<"Meta"> = {
  organization: null,
  courses: [{ id: 3, name: "Massaj", is_active: true }],
  districts: [],
  sources: [],
  operators: [
    { id: 1, name: "Aziza", is_active: true },
    { id: 2, name: "Barno", is_active: true },
  ],
  first_day: "2026-06-01",
  last_day: "2026-12-22",
  has_work: true,
  freshness: [],
};

export const work = (change: Partial<Work> = {}): Work => ({
  handled: 47,
  statuses: { keladi: 12, oylayapti: 10, kotarmadi: 9, rad_etdi: 12, raqam_yoq: 3, none: 1 },
  comments: 32,
  response: {
    leads: 44,
    calendar: { average: 57_600, median: 1_800, p90: 72_000 },
    working: { average: 2_520, median: 720, p90: 100_800 },
  },
  ...change,
});

const aziza: Row = { operator: { id: 1, name: "Aziza" }, work: work() };
const barno: Row = {
  operator: { id: 2, name: "Barno" },
  work: work({
    handled: 94,
    statuses: { keladi: 20, oylayapti: 20, kotarmadi: 30, rad_etdi: 20, raqam_yoq: 4, none: 0 },
    comments: 51,
    response: {
      leads: 90,
      calendar: { average: 7_200, median: 900, p90: 9_000 },
      working: { average: 600, median: 300, p90: 1_200 },
    },
  }),
};
/** The source does not tell who it was, and nobody knows how soon the answer came. */
const nobody: Row = {
  operator: null,
  work: work({
    handled: 3,
    statuses: { keladi: 1, oylayapti: 0, kotarmadi: 2, rad_etdi: 0, raqam_yoq: 0, none: 0 },
    comments: 0,
    response: {
      leads: 0,
      calendar: { average: null, median: null, p90: null },
      working: { average: null, median: null, p90: null },
    },
  }),
};

const period = { first_day: "2026-12-16", last_day: "2026-12-22" };

/** A lead of two operators counts once, so the total is less than the sum of the rows. */
export const everybody: Schema<"OperatorTable"> = {
  period,
  rows: [aziza, barno, nobody],
  total: work({ handled: 140, comments: 83 }),
};

export const ownWork: Schema<"OperatorTable"> = { period, rows: [aziza], total: aziza.work };

export const nothing: Schema<"OperatorTable"> = { period, rows: [], total: null };

export const daily: Schema<"OperatorsDaily"> = {
  period,
  total: [
    { day: "2026-12-21", handled: 20, statuses: { keladi: 5, oylayapti: 5, kotarmadi: 5, rad_etdi: 5, raqam_yoq: 0, none: 0 } },
    { day: "2026-12-22", handled: 4, statuses: { keladi: 4, oylayapti: 0, kotarmadi: 0, rad_etdi: 0, raqam_yoq: 0, none: 0 } },
  ],
  operators: [],
};
