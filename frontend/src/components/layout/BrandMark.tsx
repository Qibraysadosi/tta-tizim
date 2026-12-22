import { cx } from "@/lib/cx";

/** Five tally strokes, as people count on paper: four upright and one across. `count` draws the first ones only. */
export function BrandMark({ count = 5, className }: { count?: number; className?: string }) {
  const upright = [4.5, 9.5, 14.5, 19.5].slice(0, Math.min(count, 4)).map((x) => `M${x} 4.5v15`);
  return (
    <svg
      viewBox="0 0 24 24"
      className={cx("shrink-0", className ?? "size-6")}
      fill="none"
      stroke="currentColor"
      strokeWidth="2.25"
      strokeLinecap="round"
      aria-hidden="true"
    >
      <path d={`${upright.join("")}${count >= 5 ? "M1.75 16.75l20.5-9.5" : ""}`} />
    </svg>
  );
}
