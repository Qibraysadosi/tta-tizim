import { expect, test } from "vitest";
import { visiblePages } from "./pagination";
import { sortRows } from "./sorting";

test("figures that cannot be calculated stay at the end in both directions", () => {
  const rows = [3, null, 1, 2, null];
  expect(sortRows(rows, (row) => row, false)).toEqual([1, 2, 3, null, null]);
  expect(sortRows(rows, (row) => row, true)).toEqual([3, 2, 1, null, null]);
  expect(rows).toEqual([3, null, 1, 2, null]);
});

test("names are compared without regard to case; equal rows keep their order", () => {
  expect(sortRows(["Sardor", "aziz", "Dilnoza"], (row) => row, false)).toEqual(["aziz", "Dilnoza", "Sardor"]);
  const rows = [
    { id: 1, count: 5 },
    { id: 2, count: 5 },
  ];
  expect(sortRows(rows, (row) => row.count, true).map((row) => row.id)).toEqual([1, 2]);
});

test.each([
  [1, 1, [1]],
  [1, 3, [1, 2, 3]],
  [1, 9, [1, 2, null, 9]],
  [5, 9, [1, null, 4, 5, 6, null, 9]],
  [9, 9, [1, null, 8, 9]],
  [3, 5, [1, 2, 3, 4, 5]],
])("page %d of %d shows the buttons %j", (page, pages, expected) => {
  expect(visiblePages(page, pages)).toEqual(expected);
});
