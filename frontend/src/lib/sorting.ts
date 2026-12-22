export interface Sort {
  key: string;
  descending: boolean;
}

export type SortValue = string | number | null;

/** The Uzbek alphabet: five letters of two characters stand at its end. C and W occur in foreign names only. */
const ALPHABET = "a b c d e f g h i j k l m n o p q r s t u v w x y z o' g' sh ch ng".split(" ");
const LETTER = /[og]'|[sc]h|ng(?!')|[a-z]/g;

/**
 * Text that sorts by plain comparison in the order of the Uzbek alphabet: Olim, Zafar, O'tkir, G'ani, Shahlo, Chori;
 * the same as `name_order` in backend/app/services/metrics/exam.py. Written by hand, because Chrome has no Uzbek
 * collation and silently takes another one.
 *
 * Every letter becomes one character that stands after spaces, digits and signs ("Ali Zafar" comes before "Alibek")
 * and before Cyrillic.
 */
export function sortKey(text: string): string {
  return text
    .toLowerCase()
    .replace(/[`ʻʼ‘’]/g, "'")
    .replace(LETTER, (letter) => String.fromCharCode(0x100 + ALPHABET.indexOf(letter)));
}

/** Compares two cells; "cannot be calculated" (null) always goes last, whatever the direction. */
function compare(a: SortValue, b: SortValue, descending: boolean): number {
  if (a === null || b === null) return Number(a === null) - Number(b === null);
  if (a === b) return 0;
  const isBefore = typeof a === "number" && typeof b === "number" ? a < b : String(a) < String(b);
  return isBefore === descending ? 1 : -1;
}

/** Sorted copy; rows with equal values keep their order. */
export function sortRows<Row>(rows: readonly Row[], valueOf: (row: Row) => SortValue, descending: boolean): Row[] {
  const keyOf = (value: SortValue) => (typeof value === "string" ? sortKey(value) : value);
  return rows
    .map((row) => ({ row, key: keyOf(valueOf(row)) }))
    .sort((a, b) => compare(a.key, b.key, descending))
    .map(({ row }) => row);
}
