import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { formatMonth, nameDay, nameMonth, nameWeek, recentDays, recentMonths, recentWeeks } from "./calendar";

const TUESDAY = "2026-12-22";

beforeEach(() => vi.useFakeTimers({ now: new Date(`${TUESDAY}T04:41:00Z`) }));
afterEach(() => vi.useRealTimers());

test("the newest unit ends today, every other one the day before the next begins", () => {
  expect(recentDays(TUESDAY, 3)).toEqual([
    { from: "2026-12-22", to: "2026-12-22" },
    { from: "2026-12-21", to: "2026-12-21" },
    { from: "2026-12-20", to: "2026-12-20" },
  ]);
  expect(recentWeeks(TUESDAY, 3)).toEqual([
    { from: "2026-12-21", to: "2026-12-22" },
    { from: "2026-12-14", to: "2026-12-20" },
    { from: "2026-12-07", to: "2026-12-13" },
  ]);
  expect(recentMonths("2027-01-31", 4)).toEqual([
    { from: "2027-01-01", to: "2027-01-31" },
    { from: "2026-12-01", to: "2026-12-31" },
    { from: "2026-11-01", to: "2026-11-30" },
    { from: "2026-10-01", to: "2026-10-31" },
  ]);
});

test("units near today are called what people call them, with their dates beside", () => {
  expect(recentDays(TUESDAY, 3).map((day) => nameDay(day, TUESDAY))).toEqual([
    { label: "Bugun", note: "22-dekabr, seshanba" },
    { label: "Kecha", note: "21-dekabr, dushanba" },
    { label: "20-dekabr", note: "yakshanba" },
  ]);
  expect(recentWeeks(TUESDAY, 4).map((week) => nameWeek(week, TUESDAY))).toEqual([
    { label: "Shu hafta", note: "21–22-dekabr" },
    { label: "O'tgan hafta", note: "14–20-dekabr" },
    { label: "7–13-dekabr" },
    { label: "30-noyabr – 6-dekabr" },
  ]);
  expect(recentMonths(TUESDAY, 3).map((month) => nameMonth(month, TUESDAY))).toEqual([
    { label: "Shu oy", note: "1–22-dekabr" },
    { label: "Noyabr" },
    { label: "Oktabr" },
  ]);
});

test("a month of another year keeps its year", () => {
  expect([formatMonth("2027-01-05", "2027-01-31"), formatMonth("2026-12-31", "2027-01-31")]).toEqual([
    "Yanvar",
    "2026-yil dekabr",
  ]);
});
