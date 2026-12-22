/**
 * Calendar days of Tashkent.
 *
 * The API sends moments in UTC and days as "2026-12-22". The panel always shows Tashkent time, also when the
 * phone is set to another time zone, so no function here ever reads the device's local time.
 */

/** A calendar day in Tashkent: "2026-12-22". Strings of this shape sort and compare correctly. */
export type Day = string;

const DAY_MS = 86_400_000;

const tashkentClock = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Tashkent",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

/** Splits a moment into the Tashkent day and wall-clock time ("09:41"). */
export function toTashkent(moment: Date): { day: Day; time: string } {
  const parts = Object.fromEntries(tashkentClock.formatToParts(moment).map(({ type, value }) => [type, value]));
  return {
    day: `${parts.year ?? ""}-${parts.month ?? ""}-${parts.day ?? ""}`,
    time: `${parts.hour ?? ""}:${parts.minute ?? ""}`,
  };
}

export function today(): Day {
  return toTashkent(new Date()).day;
}

/** Midnight UTC of the day: only for arithmetic, never for display. */
const toUtc = (day: Day) => Date.parse(`${day}T00:00:00Z`);

const fromUtc = (ms: number): Day => new Date(ms).toISOString().slice(0, 10);

/** True for a real calendar day: rejects "2026-02-30" and any other text. */
export function isDay(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const ms = toUtc(value);
  return !Number.isNaN(ms) && fromUtc(ms) === value;
}

export function addDays(day: Day, count: number): Day {
  return fromUtc(toUtc(day) + count * DAY_MS);
}

/** Whole days from `from` to `to`; negative when `to` is earlier. */
export function daysBetween(from: Day, to: Day): number {
  return Math.round((toUtc(to) - toUtc(from)) / DAY_MS);
}

/** 0 = Monday … 6 = Sunday. */
export function weekday(day: Day): number {
  return (new Date(toUtc(day)).getUTCDay() + 6) % 7;
}

export function weekStart(day: Day): Day {
  return addDays(day, -weekday(day));
}

export function monthStart(day: Day): Day {
  return `${day.slice(0, 7)}-01`;
}
