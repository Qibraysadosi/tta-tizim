/** Joins class names and skips the empty ones: `cx("p-4", active && "text-accent")`. */
export function cx(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(" ");
}
