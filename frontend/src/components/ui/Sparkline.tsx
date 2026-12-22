import { cx } from "@/lib/cx";

interface SparklineProps {
  /** Oldest first; null is a day without data and leaves a gap. */
  values: readonly (number | null)[];
  className?: string;
}

const WIDTH = 96;
const HEIGHT = 32;
const INSET = 4;

/** Shape of the last days beside a figure: the past in grey, today as a dot. The figure itself carries the value. */
export function Sparkline({ values, className }: SparklineProps) {
  const known = values.filter((value) => value !== null);
  if (known.length < 2) return null;

  const top = Math.max(...known);
  const bottom = Math.min(0, ...known);
  const x = (index: number) => INSET + (index / (values.length - 1)) * (WIDTH - 2 * INSET);
  const y = (value: number) => HEIGHT - INSET - ((value - bottom) / (top - bottom || 1)) * (HEIGHT - 2 * INSET);

  const path = values
    .map((value, index) => {
      if (value === null) return "";
      const isStart = index === 0 || values[index - 1] === null;
      return `${isStart ? "M" : "L"}${x(index).toFixed(1)} ${y(value).toFixed(1)}`;
    })
    .join("");
  const last = values.at(-1) ?? null;

  return (
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className={cx("shrink-0", className ?? "h-8 w-24")} aria-hidden="true">
      <path d={path} fill="none" stroke="var(--rule-strong)" strokeWidth="1.75" strokeLinejoin="round" strokeLinecap="round" />
      {last !== null && (
        <circle cx={x(values.length - 1)} cy={y(last)} r="3.25" fill="var(--accent)" stroke="var(--sheet)" strokeWidth="1.5" />
      )}
    </svg>
  );
}
