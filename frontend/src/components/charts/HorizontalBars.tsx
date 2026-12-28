import { Link } from "react-router-dom";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { formatNumber, formatPercent } from "@/lib/format";

export interface BarItem {
  key: string | number;
  name: string;
  value: number | null;
  /** Page with the details; the row becomes a link. */
  to?: string;
  /** Draws the bar in grey: "tanilmagan". */
  isRest?: boolean;
  /**
   * "Boshqalar", many small things as one line: it has no bar, because next to its sum the things that are to be
   * compared would all look small.
   */
  isTail?: boolean;
}

interface HorizontalBarsProps {
  /** Says what is compared; read out by a screen reader. */
  label: string;
  /** Drawn in the given order: sort by value, largest first. */
  items: readonly BarItem[];
  format?: (value: number | null) => string;
  /** Adds each item's share of the sum. Leave it out for averages and prices, which have no meaningful sum. */
  showShare?: boolean;
  /** Of what the shares are, when one thing may be counted in several items. */
  total?: number;
}

/**
 * Named things compared by size: courses, districts, sources. Plain HTML, not SVG: names are long, every value is
 * printed, rows can be links, and a screen reader gets an ordinary list.
 */
export function HorizontalBars({ label, items, format = formatNumber, showShare = false, total }: HorizontalBarsProps) {
  const largest = Math.max(0, ...items.map((item) => (item.isTail ? 0 : (item.value ?? 0))));
  const whole = total ?? items.reduce((sum, item) => sum + (item.value ?? 0), 0);
  if (largest === 0) return <p className="py-6 text-center text-ink-3">{t("chart.empty")}</p>;

  return (
    <ol aria-label={label} className="-mx-2">
      {items.map(({ key, name, value, to, isRest, isTail }) => {
        const body = (
          <>
            <span className="min-w-0 flex-1 lg:w-[38%] lg:max-w-60 lg:flex-none">{name}</span>
            <span className={cx("order-last w-full lg:order-none lg:w-auto lg:flex-1", !isTail && "h-2.5")}>
              {/* Zero is a thin line, an unknown value has no bar at all */}
              {value !== null && !isTail && (
                <span
                  className={cx("block h-full min-w-[2px] rounded-r-mark", isRest ? "bg-holatsiz" : "bg-accent")}
                  style={{ width: `${(value / largest) * 100}%` }}
                />
              )}
            </span>
            <span className="whitespace-nowrap text-right font-semibold lg:min-w-12">{format(value)}</span>
            {showShare && (
              <span className="w-12 text-right text-small text-ink-3">
                {formatPercent(value === null ? null : value / whole)}
              </span>
            )}
          </>
        );
        const row = "flex flex-wrap items-baseline gap-x-3 gap-y-1.5 rounded-control px-2 py-2 lg:flex-nowrap lg:items-center lg:py-1.5";
        return (
          <li key={key}>
            {to ? (
              <Link to={to} className={cx(row, "hover:bg-sunken active:bg-sunken")}>
                {body}
              </Link>
            ) : (
              <div className={row}>{body}</div>
            )}
          </li>
        );
      })}
    </ol>
  );
}
