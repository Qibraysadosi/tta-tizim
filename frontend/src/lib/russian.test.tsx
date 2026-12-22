/** Another language needs a dictionary and nothing else (TZ 4.15): plural forms and word order, tried in Russian. */
import { render } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { StatTile } from "@/components/ui/StatTile";
import { formatDay, formatDayShort, formatDuration, formatPeriod, formatWorkTime } from "./format";

vi.mock("@/i18n", async () => {
  const { uz } = await import("@/i18n/uz");
  const { createTranslator } = await import("@/i18n/translator");
  const russian = {
    "duration.minutes": { one: "{count} минута", few: "{count} минуты", other: "{count} минут" },
    "duration.hours": { one: "{count} час", few: "{count} часа", other: "{count} часов" },
    "date.day": "{day} {month}",
    "date.day_short": "{day} {month}",
    "date.with_year": "{day} {year} г.",
    "month.12": "декабря",
    "month_short.12": "дек",
    "delta.sentence": "{change}, чем {previous}",
    "delta.more": "на {value} больше",
    "delta.previous_period": "в прошлом периоде",
  };
  const { t, tn, has } = createTranslator({ ...uz, ...russian }, "ru");
  return { t, tn, hasMessage: has };
});

beforeEach(() => vi.setSystemTime(new Date("2026-12-22T04:41:00Z")));
afterEach(() => vi.useRealTimers());

test("durations take the plural form of their number", () => {
  expect([60, 180, 300, 2 * 3600 + 21 * 60].map(formatDuration)).toEqual(["1 минута", "3 минуты", "5 минут", "2 часа 21 минута"]);
  expect(formatWorkTime(27 * 3600)).toBe("27 часов");
});

test("dates take the order of the language", () => {
  expect([formatDay("2026-12-22"), formatDay("2025-12-22")]).toEqual(["22 декабря", "22 декабря 2025 г."]);
  expect(formatDayShort("2026-12-22")).toBe("22 дек");
  expect(formatPeriod("2026-12-16", "2026-12-22")).toBe("16–22 декабря");
});

test("a change may stand before what it is compared with", () => {
  const { container } = render(<StatTile label="Лиды" value="148" delta={{ value: 0.12, goodWhen: "up" }} />);
  expect(container).toHaveTextContent("Лиды148на 12% больше, чем в прошлом периоде");
});
