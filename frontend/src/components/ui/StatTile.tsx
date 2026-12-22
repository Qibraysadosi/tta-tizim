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
   * 0.032 is 3,2 percentage points more.
   */
  value: number | null;
  kind?: "ratio" | "points";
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
  /** Second line when there is no comparison: "noyob odamlar: 132". */
  note?: ReactNode;
  trend?: readonly (number | null)[];
  /** Page with the details; the whole tile becomes a link. */
  to?: string;
  /** `lead` is the one figure the page starts with. */
  size?: "normal" | "lead";
}

/** One figure of the panel: name, value, direction. Put several into a `TileGrid`. */
export function StatTile({ label, value, unit, delta, note, trend, to, size = "normal" }: StatTileProps) {
  const isLead = size === "lead";
  const body = (
    <>
      <p className="flex items-start gap-1 text-small font-medium text-ink-2 lg:text-body">
        <span className="min-w-0 flex-1">{label}</span>
        {to && <Icon name="chevron-right" className="mt-px size-4 text-ink-3" />}
      </p>
      <div className="mt-auto flex items-end justify-between gap-3 pt-1.5">
        {/* The unit may move to the next line in a narrow tile; the figure itself never breaks */}
        <p className="flex min-w-0 flex-wrap items-baseline gap-x-1">
          <span
            className={cx("whitespace-nowrap font-semibold tracking-tight", isLead ? "text-figure-lg" : "text-figure")}
          >
            {value}
          </span>
          {unit && <span className="font-medium text-ink-2">{unit}</span>}
        </p>
        {trend && <Sparkline values={trend} className={isLead ? "mb-1.5 h-12 w-36" : "mb-1 hidden h-8 w-24 xl:block"} />}
      </div>
      <div className="min-h-[1.125rem] pt-1 text-small text-ink-3">{delta ? <DeltaText {...delta} long={isLead} /> : note}</div>
    </>
  );
  const box = cx("flex flex-col bg-sheet px-4 py-3.5 lg:px-5 lg:py-4", isLead && "col-span-2");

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
    kind === "ratio"
      ? formatPercent(Math.abs(value))
      : t("delta.points", { value: formatNumber(Math.abs(value) * 100, 1) });
  const isGood = goodWhen === (isUp ? "up" : "down");
  const tone = goodWhen === "none" ? "text-ink-2" : isGood ? "text-success" : "text-danger";

  return (
    <span className="flex items-baseline gap-1">
      <Icon name={isUp ? "arrow-up" : "arrow-down"} className={cx("size-3 self-center", tone)} strokeWidth={3} />
      <span>
        <span className={long ? undefined : "sr-only"}>{comparedTo ?? t("delta.previous_period")} </span>
        <span className={cx("font-medium", tone)}>{t(isUp ? "delta.more" : "delta.less", { value: amount })}</span>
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
