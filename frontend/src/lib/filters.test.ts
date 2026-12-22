import { describe, expect, test } from "vitest";
import {
  countActive,
  FILTER_FIELDS,
  keepFilterParams,
  NO_IDS,
  parseFilters,
  type Period,
  periodRange,
  toQueryString,
  toUrlParams,
} from "./filters";

const TUESDAY = "2026-12-22";
const parse = (search: string) => parseFilters(new URLSearchParams(search), TUESDAY);

test.each<[Exclude<Period, "custom">, string, string]>([
  ["today", "2026-12-22", "2026-12-22"],
  ["yesterday", "2026-12-21", "2026-12-21"],
  ["this_week", "2026-12-21", "2026-12-22"],
  ["last_week", "2026-12-14", "2026-12-20"],
  ["this_month", "2026-12-01", "2026-12-22"],
  ["last_month", "2026-11-01", "2026-11-30"],
  ["7d", "2026-12-16", "2026-12-22"],
  ["30d", "2026-11-23", "2026-12-22"],
  ["90d", "2026-09-24", "2026-12-22"],
])("%s is %s … %s", (period, from, to) => {
  expect(periodRange(period, TUESDAY)).toEqual({ from, to });
});

test("last month on 31 March is February", () => {
  expect(periodRange("last_month", "2026-03-31")).toEqual({ from: "2026-02-01", to: "2026-02-28" });
});

describe("reading the address", () => {
  test("an empty address means the last seven days without restrictions", () => {
    expect(parse("")).toEqual({ period: "7d", from: "2026-12-16", to: "2026-12-22", ids: NO_IDS });
  });

  test("reads every field; 0 stands for what was not recognised", () => {
    expect(parse("period=today&course_id=7&course_id=3&district_id=0&source_id=2&operator_id=11")).toEqual({
      period: "today",
      from: "2026-12-22",
      to: "2026-12-22",
      ids: { course: [3, 7], district: [0], source: [2], operator: [11] },
    });
  });

  test("two dates are enough for a custom period, in either order", () => {
    const expected = { period: "custom", from: "2026-12-01", to: "2026-12-15" };
    expect(parse("period=custom&from=2026-12-01&to=2026-12-15")).toMatchObject(expected);
    expect(parse("from=2026-12-15&to=2026-12-01")).toMatchObject(expected);
  });

  test("a named period wins over dates that were left in the address", () => {
    expect(parse("period=yesterday&from=2026-01-01&to=2026-01-31")).toMatchObject({ from: "2026-12-21" });
  });

  test.each(["period=custom", "period=forever", "from=2026-12-01", "from=2026-02-30&to=2026-03-01"])(
    "falls back to the default period for %s",
    (search) => {
      expect(parse(search).period).toBe("7d");
    },
  );

  test("every lead has a source, so nothing can be asked for an unknown one", () => {
    expect(parse("source_id=0&source_id=2").ids.source).toEqual([2]);
  });

  test("ignores ids that are not whole numbers", () => {
    expect(parse("course_id=abc&course_id=-1&course_id=2.5&course_id=4&course_id=4&course_id=").ids.course).toEqual([4]);
  });
});

test("the address is short and survives a round trip", () => {
  expect(toUrlParams(parse("")).toString()).toBe("");
  for (const search of [
    "period=30d&course_id=3&course_id=7&operator_id=0",
    "period=custom&from=2026-12-01&to=2026-12-15&district_id=4",
  ]) {
    expect(toUrlParams(parse(search)).toString()).toBe(search);
  }
});

test("the API gets exact days, and the same choice always gives the same text", () => {
  expect(toQueryString(parse("period=this_week&course_id=7&course_id=3"), FILTER_FIELDS)).toBe(
    "from=2026-12-21&to=2026-12-22&course_id=3&course_id=7",
  );
  const ticked = { ...parse(""), ids: { ...NO_IDS, course: [7, 3] } };
  expect(toQueryString(ticked, FILTER_FIELDS)).toBe("from=2026-12-16&to=2026-12-22&course_id=3&course_id=7");
  expect(toUrlParams(ticked).toString()).toBe("course_id=3&course_id=7");
});

test("links to other pages keep the filters and nothing else", () => {
  const params = new URLSearchParams("q=ali&period=30d&page=4&course_id=3&course_id=7");
  expect(keepFilterParams(params).toString()).toBe("period=30d&course_id=3&course_id=7");
});

test("counts restricted fields, not chosen values", () => {
  const filters = parse("course_id=1&course_id=2&operator_id=0");
  expect(countActive(filters, FILTER_FIELDS)).toBe(2);
  expect(countActive(filters, ["course", "source"])).toBe(1);
});
