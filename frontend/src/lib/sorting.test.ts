import { expect, test, vi } from "vitest";
import { visiblePages } from "./pagination";
import { sortRows } from "./sorting";

/** Sorted by themselves, from the first letter. */
const inOrder = (names: string[]) => sortRows(names, (name) => name, false);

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

test("names stand in the order of the Uzbek alphabet, also in a browser without its rules", () => {
  // Any order that the browser might offer must not be asked.
  vi.spyOn(String.prototype, "localeCompare").mockImplementation(() => {
    throw new Error("Chrome has no Uzbek collation");
  });
  const names = ["Abror", "Davron", "Gulnora", "Nargiza", "Nigora", "Olim", "Sardor", "Zafar"];
  const ofTwoCharacters = ["O'tkir", "G'ani", "Shahlo", "Chori"];
  expect(inOrder([...ofTwoCharacters, ...names].reverse())).toEqual([...names, ...ofTwoCharacters]);
  expect(inOrder(["Bong", "Bonu", "Bon'gul"])).toEqual(["Bon'gul", "Bonu", "Bong"]);
});

test("an apostrophe may be typed in any way; words, digits and Cyrillic have their places", () => {
  expect(inOrder(["O‘tkir B", "Oʻtkir A", "O'tkir C", "Zafar"])).toEqual(["Zafar", "Oʻtkir A", "O‘tkir B", "O'tkir C"]);
  expect(inOrder(["Ғулом", "Alibek", "Ali Zafar", "7-guruh"])).toEqual(["7-guruh", "Ali Zafar", "Alibek", "Ғулом"]);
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
