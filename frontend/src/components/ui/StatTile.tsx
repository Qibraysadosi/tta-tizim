import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { formatNumber, formatPercent } from "@/lib/format";
import { Icon } from "./icons";
import { Sparkline } from "./Sparkline";

export interface Delta {
  /**
   * Change against the previous period; null when it cannot be calculated.
   * `kind: "ratio"`: 0.12 is "12% more". `kind: "points"` for figures that are percentages themselves:
   * 0.032 is 3,2 percentage points more. `kind: "price"`: 0.12 is "12% dearer".
   */
  value: number | null;
  kind?: "ratio" | "points" | "price";
  /** Which direction is good news; "none" for figures that are neither good nor bad. */
  goodWhen: "up" | "down" | "none";
  /** What it is compared with, in the "-dan" case: "kechagidan"; "oldingi davrdan" by default. */
  comparedTo?: string;
}

interface StatTileProps {
  label: string;
  /** Already formatted; "—" when there is nothing to show. */
  value: string;
  /** Printed smaller after the value: "so'm", "soat". */
  unit?: string;
  delta?: Delta;
  /** Line under the figure, above the comparison if there is one: "500 ta lid". */
  note?: ReactNode;
  trend?: readonly (number | null)[];
  /** Page with the details; the whole tile becomes a link. */
  to?: string;
  /** `lead` is the one figure the page starts with. */
  size?: "normal" | "lead";
  /**
   * Somebody has to act on this figure; not while it is zero. `attention`: it is already bad, such as students who may
   * not take the exam. `warning`: it can still be put right, such as leads without an answer.
   */
  tone?: "attention" | "warning";
}

const TONES = { attention: "text-danger", warning: "text-warn" };

/** With more characters than "999 999" and a sign, a figure does not fit into a tile of a phone in the usual size. */
const LONG_FIGURE = 8;

/** One figure of the panel: name, value, direction. Put several into a `TileGrid`. */
export function StatTile({ label, value, unit, delta, note, trend, to, size = "normal", tone }: StatTileProps) {
  const isLead = size === "lead";
  const body = (
    <>
      <p className="flex items-start gap-1 text-small font-medium text-ink-2 lg:text-body">
        <span className="min-w-0 flex-1">{label}</span>
        {to && <Icon name="chevron-right" className="mt-px size-4 text-ink-3" />}
      </p>
      <div className="flex items-end justify-between gap-3 pt-1.5">
        {/* The unit may move to the next line in a narrow tile, "2 soat 15 daqiqa" breaks after the hours; a number never
            breaks (its spaces are non-breaking), so a long one is printed smaller */}
        <p className="flex min-w-0 flex-wrap items-baseline gap-x-1">
          <span
            className={cx(
              "font-semibold tracking-tight",
              tone && TONES[tone],
              isLead ? "text-figure-lg" : value.length > LONG_FIGURE ? "text-figure-sm" : "text-figure",
            )}
          >
            {value}
          </span>
          {/* Four tiles beside the menu of a tablet: a smaller unit keeps "120 / 120 soat" in one line */}
          {unit && <span className="font-medium text-ink-2 lg:max-xl:text-small">{unit}</span>}
          {/* Beside the figure: in front of the label it would push a long one into a second line */}
          {tone && <Icon name="alert" className={cx("ml-0.5 size-5 self-center", TONES[tone])} strokeWidth={2} />}
        </p>
        {trend && <Sparkline values={trend} className={isLead ? "mb-1.5 h-12 w-36" : "mb-1 hidden h-8 w-24 xl:block"} />}
      </div>
      <div className="min-h-[1.375rem] pt-1 text-small text-ink-3">
        {note}
        {delta && <DeltaText {...delta} long={isLead} />}
      </div>
    </>
  );
  // Name, figure and note are three rows of the whole grid: neighbouring figures stand on one line, whatever is written
  // above and below them.
  const box = cx("row-span-3 grid grid-rows-subgrid bg-sheet px-4 py-3.5 lg:px-5 lg:py-4", isLead && "col-span-2");

  return to ? (
    <Link to={to} className={cx(box, "transition-colors hover:bg-sunken focus-visible:-outline-offset-2 active:bg-sunken")}>
      {body}
    </Link>
  ) : (
    <div className={box}>{body}</div>
  );
}

function DeltaText({ value, kind = "ratio", goodWhen, comparedTo, long }: Delta & { long: boolean }) {
  if (value === null) return null;
  // Judged as printed, with one decimal: a change that rounds to zero is "no change".
  if (Math.abs(value) < 0.0005) return <span className="font-medium text-ink-2">{t("delta.same")}</span>;

  const isUp = value > 0;
  const amount =
    kind === "points"
      ? t("delta.points", { value: formatNumber(Math.abs(value) * 100, 1) })
      : formatPercent(Math.abs(value));
  const [more, less] = kind === "price" ? (["delta.dearer", "delta.cheaper"] as const) : (["delta.more", "delta.less"] as const);
  // The language decides whether the change stands before or after what it is compared with.
  const sentence = t("delta.sentence", { previous: comparedTo ?? t("delta.previous_period") });
  const [before = "", after = ""] = sentence.split("{change}");
  const context = long ? undefined : "sr-only";
  const isGood = goodWhen === (isUp ? "up" : "down");
  const tone = goodWhen === "none" ? "text-ink-2" : isGood ? "text-success" : "text-danger";

  return (
    <span className="flex items-baseline gap-1">
      <Icon name={isUp ? "arrow-up" : "arrow-down"} className={cx("size-3 self-center", tone)} strokeWidth={3} />
      <span>
        {before && <span className={context}>{before}</span>}
        <span className={cx("font-medium", tone)}>{t(isUp ? more : less, { value: amount })}</span>
        {after && <span className={context}>{after}</span>}
      </span>
    </span>
  );
}

/**
 * Tiles in ruled cells, like the squares of a register: two columns on a phone, four on a computer.
 * The hairlines belong to the tiles, so an incomplete last row stays blank paper.
 */
export function TileGrid({ children }: { children: ReactNode }) {
  return (
    <div className="overflow-hidden border-y border-rule bg-sheet lg:rounded-sheet lg:border">
      <div className="-mb-px -mr-px grid grid-cols-2 *:border-b *:border-r *:border-rule lg:grid-cols-4">{children}</div>
    </div>
  );
}
