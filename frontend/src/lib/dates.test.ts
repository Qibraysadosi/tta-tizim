import { afterEach, expect, test, vi } from "vitest";
import { addDays, daysBetween, isDay, monthStart, today, toTashkent, weekday, weekStart } from "./dates";

afterEach(() => vi.useRealTimers());

test("the day in Tashkent starts five hours before the day in UTC", () => {
  expect(toTashkent(new Date("2026-12-31T18:59:59Z"))).toEqual({ day: "2026-12-31", time: "23:59" });
  expect(toTashkent(new Date("2026-12-31T19:00:00Z"))).toEqual({ day: "2027-01-01", time: "00:00" });

  vi.useFakeTimers({ now: new Date("2026-12-31T19:00:00Z") });
  expect(today()).toBe("2027-01-01");
});

test("arithmetic crosses months and leap days", () => {
  expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
  expect(addDays("2028-03-01", -1)).toBe("2028-02-29");
  expect(daysBetween("2026-02-27", "2026-03-02")).toBe(3);
  expect(daysBetween("2026-03-02", "2026-02-27")).toBe(-3);
});

test("weeks start on Monday", () => {
  expect(weekday("2026-12-21")).toBe(0);
  expect(weekday("2026-12-27")).toBe(6);
  expect(weekStart("2026-12-27")).toBe("2026-12-21");
  expect(weekStart("2026-12-21")).toBe("2026-12-21");
  expect(monthStart("2026-12-22")).toBe("2026-12-01");
});

test.each(["2026-02-30", "2026-13-01", "22.12.2026", "2026-1-5", ""])("%j is not a day", (text) => {
  expect(isDay(text)).toBe(false);
});
