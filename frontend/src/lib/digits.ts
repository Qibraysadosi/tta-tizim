/** Non-breaking space: a number, its unit and its sign must stay on one line. */
export const NBSP = "\u00a0";

/**
 * "1234567.5" -> "1 234 567,5" (space between thousands, decimal comma, true minus sign).
 *
 * Written by hand instead of `Intl.NumberFormat("uz")`: a phone without Uzbek locale data would silently
 * switch to "1,234,567.5".
 */
export function groupDigits(value: number, maxFraction = 0): string {
  const rounded = Number(value.toFixed(maxFraction));
  const [whole = "0", fraction] = Math.abs(rounded).toFixed(maxFraction).split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+$)/g, NBSP);
  const tail = fraction?.replace(/0+$/, "");
  return `${rounded < 0 ? "−" : ""}${grouped}${tail ? `,${tail}` : ""}`;
}
