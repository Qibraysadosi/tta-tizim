import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import {
  formatCompact,
  formatDate,
  formatDateTime,
  formatDay,
  formatDayShort,
  formatDayWithWeekday,
  formatDuration,
  formatFileSize,
  formatMoney,
  formatNumber,
  formatPercent,
  formatPeriod,
  formatPhone,
  formatWorkTime,
  moneyParts,
} from "./format";

/** Spaces inside numbers are non-breaking; tests are easier to read with ordinary ones. */
const plain = (text: string) => text.replaceAll("\u00a0", " ");

describe("numbers", () => {
  test.each([
    [0, "0"],
    [7, "7"],
    [999, "999"],
    [1284, "1 284"],
    [12345, "12 345"],
    [1234567, "1 234 567"],
    [-1284, "−1 284"],
    [12.5, "13"],
  ])("%d -> %s", (value, text) => {
    expect(plain(formatNumber(value))).toBe(text);
  });

  test("keeps decimals only when asked and drops trailing zeros", () => {
    expect(plain(formatNumber(1234.56, 1))).toBe("1 234,6");
    expect(formatNumber(3.04, 1)).toBe("3");
    expect(formatNumber(-0.04, 1)).toBe("0");
  });

  test("a number never breaks between two lines", () => {
    expect(formatNumber(12345)).toBe("12\u00a0345");
  });

  test.each([
    [0, "0"],
    [2.5, "2,5"],
    [9_400, "9 400"],
    [12_400, "12,4 ming"],
    [999_499, "999,5 ming"],
    [999_500, "1 mln"],
    [48_250_000, "48,3 mln"],
    [1_250_000_000, "1,3 mlrd"],
  ])("compact %d -> %s", (value, text) => {
    expect(plain(formatCompact(value))).toBe(text);
  });
});

describe("percentages", () => {
  test.each([
    [0, "0%"],
    [0.375, "37,5%"],
    [0.4, "40%"],
    [1, "100%"],
    [1.25, "125%"],
    [-0.12, "−12%"],
  ])("%d -> %s", (ratio, text) => {
    expect(formatPercent(ratio)).toBe(text);
  });

  test("rounding does not hide the last exceptions", () => {
    expect(formatPercent(2999 / 3000)).toBe("99,9%");
    expect(formatPercent(0.9996)).toBe("99,9%");
    expect(formatPercent(1 / 3000)).toBe("<0,1%");
  });
});

describe("money", () => {
  test.each([
    [12_400, "UZS", "12 400 so'm"],
    [12_400.6, "UZS", "12 401 so'm"],
    [12.5, "USD", "12,50 $"],
    [1234.56, "USD", "1 234,56 $"],
    [12, "USD", "12 $"],
    [5, "KZT", "5 KZT"],
  ])("%d %s -> %s", (value, currency, text) => {
    expect(plain(formatMoney(value, currency))).toBe(text);
  });

  test("takes the text that the API sends", () => {
    expect(plain(formatMoney("1234.50", "USD"))).toBe("1 234,50 $");
    expect(plain(formatMoney("48250000.00", "UZS"))).toBe("48 250 000 so'm");
    expect([formatMoney("", "UZS"), formatMoney("yaroqsiz", "UZS")]).toEqual(["—", "—"]);
    expect(moneyParts("0.4", "USD")).toEqual({ value: "0,40", unit: "$" });
  });

  test("gives the unit apart and shortens long sums for tiles", () => {
    expect(moneyParts(48_250_000, "UZS", true)).toEqual({ value: "48,3\u00a0mln", unit: "so'm" });
    expect(moneyParts(950_000, "UZS", true)).toEqual({ value: "950\u00a0000", unit: "so'm" });
    expect(moneyParts(null, "UZS")).toEqual({ value: "—", unit: "" });
  });
});

describe("durations", () => {
  test.each([
    [0, "1 daqiqadan kam"],
    [29, "1 daqiqadan kam"],
    [45 * 60, "45 daqiqa"],
    [3599, "1 soat"],
    [8_100, "2 soat 15 daqiqa"],
    [86_399, "1 kun"],
    [27 * 3600, "1 kun 3 soat"],
    [48 * 3600, "2 kun"],
  ])("%d s -> %s", (seconds, text) => {
    expect(plain(formatDuration(seconds))).toBe(text);
  });

  test.each([
    [null, "—"],
    [45 * 60, "45 daqiqa"],
    [19_200, "5 soat 20 daqiqa"],
    [27 * 3600 + 600, "27 soat"],
  ])("working time is never counted in days: %s s -> %s", (seconds, text) => {
    expect(plain(formatWorkTime(seconds))).toBe(text);
  });
});

describe.each(["Asia/Tashkent", "America/Los_Angeles", "Pacific/Auckland"])("dates on a device in %s", (zone) => {
  beforeEach(() => {
    vi.stubEnv("TZ", zone);
    vi.useFakeTimers({ now: new Date("2026-12-22T04:41:00Z") }); // 09:41 in Tashkent
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllEnvs();
  });

  test("the test really runs in another time zone", () => {
    expect(Intl.DateTimeFormat().resolvedOptions().timeZone).toBe(zone);
  });

  test("moments are shown in Tashkent time", () => {
    expect(formatDateTime("2026-12-22T04:41:00Z")).toBe("Bugun 09:41");
    expect(formatDateTime("2026-12-21T19:30:00Z")).toBe("Bugun 00:30");
    expect(formatDateTime("2026-12-21T18:59:00Z")).toBe("Kecha 23:59");
    expect(formatDateTime("2026-12-20T06:30:00+00:00")).toBe("20-dekabr 11:30");
    expect(formatDateTime("2025-11-05T05:00:00Z")).toBe("05.11.2025 10:00");
  });

  test("days keep their number", () => {
    expect(formatDay("2026-12-22")).toBe("22-dekabr");
    expect(formatDay("2026-01-05")).toBe("5-yanvar");
    expect(formatDay("2025-12-22")).toBe("2025-yil 22-dekabr");
    expect(formatDayShort("2026-06-01")).toBe("1-iyn");
    expect(formatDayWithWeekday("2026-12-22")).toBe("22-dekabr, seshanba");
    expect(formatDate("2026-12-22")).toBe("22.12.2026");
    expect(formatDate("2026-12-21T19:30:00Z")).toBe("22.12.2026");
  });
});

test.each([
  ["2026-12-22", "2026-12-22", "22-dekabr"],
  ["2026-12-16", "2026-12-22", "16–22-dekabr"],
  ["2026-11-28", "2026-12-04", "28-noyabr – 4-dekabr"],
  ["2025-12-28", "2026-01-04", "28.12.2025 – 04.01.2026"],
])("period %s … %s -> %s", (from, to, text) => {
  vi.useFakeTimers({ now: new Date("2026-12-22T04:41:00Z") });
  expect(formatPeriod(from, to)).toBe(text);
  vi.useRealTimers();
});

test.each([
  ["+998001234567", "+998 00 123 45 67"],
  ["+998 00 *** ** 67", "+998 00 *** ** 67"],
  ["+7 000 000 00 00", "+7 000 000 00 00"],
])("phone %s -> %s, on one line", (phone, text) => {
  expect(formatPhone(phone)).toBe(text.replaceAll(" ", "\u00a0"));
});

test.each([
  [300, "1 KB"],
  [21_967, "21 KB"],
  [1_020_000, "996 KB"],
  [1_258_291, "1,2 MB"],
])("a file of %d bytes -> %s", (bytes, text) => {
  expect(plain(formatFileSize(bytes))).toBe(text);
});

test("what cannot be calculated is a dash, never zero", () => {
  const formatters = [
    formatNumber,
    formatCompact,
    formatPercent,
    formatDuration,
    formatFileSize,
    (value: number | null | undefined) => formatMoney(value, "UZS"),
  ];
  for (const format of formatters) {
    expect([null, undefined, NaN, Infinity].map((value) => format(value))).toEqual(["—", "—", "—", "—"]);
  }
  for (const format of [formatDay, formatDayShort, formatDayWithWeekday, formatDate, formatDateTime, formatPhone]) {
    expect([null, undefined, ""].map((value) => format(value))).toEqual(["—", "—", "—"]);
  }
  expect([formatDay("2026-02-30"), formatDate("yaroqsiz"), formatDateTime("yaroqsiz")]).toEqual(["—", "—", "—"]);
});
