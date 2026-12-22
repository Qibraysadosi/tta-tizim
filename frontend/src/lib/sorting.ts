export interface Sort {
  key: string;
  descending: boolean;
}

export type SortValue = string | number | null;

/** Compares two cells; "cannot be calculated" (null) always goes last, whatever the direction. */
function compare(a: SortValue, b: SortValue, descending: boolean): number {
  if (a === null || b === null) return Number(a === null) - Number(b === null);
  const order = typeof a === "number" && typeof b === "number" ? a - b : String(a).localeCompare(String(b), "uz");
  return descending ? -order : order;
}

/** Sorted copy; rows with equal values keep their order. */
export function sortRows<Row>(rows: readonly Row[], valueOf: (row: Row) => SortValue, descending: boolean): Row[] {
  return [...rows].sort((a, b) => compare(valueOf(a), valueOf(b), descending));
}
