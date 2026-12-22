import { cx } from "@/lib/cx";

export type MeterTone = "accent" | "warn" | "danger";

interface MeterProps {
  value: number;
  /** Length of the whole scale. Bars that are read one under another need the same. */
  max: number;
  /** How far the value can still get: a thin line that goes on after the bar. */
  reach?: number;
  /** The least that is needed: a mark across the scale. */
  needed?: number;
  tone?: MeterTone;
  className?: string;
}

/** Marks, not the text tones: as bars, brown "warn" and red "danger" are one colour for a colour-blind reader. */
const FILL: Record<MeterTone, string> = { accent: "bg-accent", warn: "bg-oylayapti", danger: "bg-rad-etdi" };
const TRACK: Record<MeterTone, string> = { accent: "bg-accent-soft", warn: "bg-warn-soft", danger: "bg-danger-soft" };

/**
 * One value against its limit: hours of a group out of 120, or hours of a student against the 60 of the exam. Then
 * the question is whether the line that goes on after the bar gets to the mark or ends before it.
 *
 * Only a picture of the figures that stand beside it, so a screen reader does not hear of it.
 */
export function Meter({ value, max, reach, needed, tone = "accent", className }: MeterProps) {
  const at = (amount: number) => `${Math.min(1, Math.max(0, amount / max)) * 100}%`;
  const track = reach === undefined ? TRACK[tone] : "bg-sunken";
  return (
    <div aria-hidden="true" className={cx("relative h-2.5 rounded-r-mark", track, className)}>
      {reach !== undefined && (
        <span
          className={cx("absolute left-0 top-1/2 h-[3px] -translate-y-1/2 rounded-r-full opacity-50", FILL[tone])}
          style={{ width: at(reach) }}
        />
      )}
      <span className={cx("absolute inset-y-0 left-0 min-w-[2px] rounded-r-mark", FILL[tone])} style={{ width: at(value) }} />
      {needed !== undefined && (
        <span
          className="absolute -inset-y-1 w-0.5 -translate-x-1/2 rounded-full bg-ink ring-1 ring-sheet"
          style={{ left: at(needed) }}
        />
      )}
    </div>
  );
}
