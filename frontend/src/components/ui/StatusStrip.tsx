import { Link } from "react-router-dom";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { formatNumber, formatPercent } from "@/lib/format";
import { LEAD_STATUSES, type LeadStatus, STATUS_MARK } from "@/lib/statuses";

export type StatusCounts = Readonly<Partial<Record<LeadStatus, number>>>;

interface StatusStripProps {
  counts: StatusCounts;
  /** Names and figures under the strip. Leave it out in table rows, where the columns already show them. */
  legend?: boolean;
  /** List with the leads of one status; the entries of the legend become links, except to a list that would be empty. */
  linkTo?: (status: LeadStatus) => string | undefined;
  /** The largest total among the strips of a table: a strip is then as long as its total, like a bar. */
  outOf?: number;
  className?: string;
}

/**
 * How the calls ended, as one line: the same colours in the same order on every page, so that two operators or
 * two weeks can be compared at a glance.
 */
export function StatusStrip({ counts, legend = false, linkTo, outOf, className }: StatusStripProps) {
  const parts = LEAD_STATUSES.map((status) => ({ status, count: counts[status] ?? 0 }));
  const total = parts.reduce((sum, part) => sum + part.count, 0);
  const describe = ({ status, count }: { status: LeadStatus; count: number }) =>
    `${t(`status.${status}`)} ${formatNumber(count)} (${formatPercent(count / total)})`;
  const shown = parts.filter((part) => part.count > 0);

  return (
    <div className={className}>
      <div
        role="img"
        aria-label={`${t("status.strip")}: ${total > 0 ? shown.map(describe).join(", ") : t("chart.empty")}`}
        className={cx("flex gap-0.5 overflow-hidden rounded-mark", legend ? "h-3.5" : "h-2.5", total === 0 && "bg-sunken")}
        style={outOf ? { width: `${(total / outOf) * 100}%` } : undefined}
      >
        {shown.map(({ status, count }) => (
          <span
            key={status}
            title={describe({ status, count })}
            className="min-w-[3px] basis-0 rounded-[1px]"
            style={{ flexGrow: count, backgroundColor: STATUS_MARK[status] }}
          />
        ))}
      </div>
      {legend && (
        <ul className={cx("grid grid-cols-2 gap-x-6 sm:grid-cols-3 lg:gap-x-10", linkTo ? "mt-1.5" : "mt-3 gap-y-1.5")}>
          {parts.map(({ status, count }) => (
            <li key={status}>
              <LegendEntry
                status={status}
                count={count}
                to={count > 0 ? linkTo?.(status) : undefined}
                hasRoom={linkTo !== undefined}
              />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

interface LegendEntryProps {
  status: LeadStatus;
  count: number;
  to: string | undefined;
  /** As high as the links beside it. */
  hasRoom: boolean;
}

function LegendEntry({ status, count, to, hasRoom }: LegendEntryProps) {
  const body = (
    <>
      <span className="size-2.5 shrink-0 rounded-[2px]" style={{ backgroundColor: STATUS_MARK[status] }} />
      <span className="min-w-0 flex-1 truncate text-ink-2">{t(`status.${status}`)}</span>
      <span className="font-semibold">{formatNumber(count)}</span>
    </>
  );
  const row = cx("flex items-center gap-2 text-small", hasRoom && "min-h-11 lg:min-h-9");
  return to ? (
    <Link to={to} className={cx(row, "-mx-2 rounded-control px-2 hover:bg-sunken active:bg-sunken")}>
      {body}
    </Link>
  ) : (
    <div className={row}>{body}</div>
  );
}
