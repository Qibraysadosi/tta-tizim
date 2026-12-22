import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { formatNumber, formatPercent } from "@/lib/format";
import { LEAD_STATUSES, type LeadStatus, STATUS_MARK } from "@/lib/statuses";

export type StatusCounts = Readonly<Partial<Record<LeadStatus, number>>>;

interface StatusStripProps {
  counts: StatusCounts;
  /** Names and figures under the strip. Leave it out in table rows, where the columns already show them. */
  legend?: boolean;
  className?: string;
}

/**
 * How the calls ended, as one line: the same colours in the same order on every page, so that two operators or
 * two weeks can be compared at a glance.
 */
export function StatusStrip({ counts, legend = false, className }: StatusStripProps) {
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
        <ul className="mt-3 grid grid-cols-2 gap-x-6 gap-y-1.5 sm:grid-cols-3 lg:gap-x-10">
          {parts.map(({ status, count }) => (
            <li key={status} className="flex items-center gap-2 text-small">
              <span className="size-2.5 shrink-0 rounded-[2px]" style={{ backgroundColor: STATUS_MARK[status] }} />
              <span className="min-w-0 flex-1 truncate text-ink-2">{t(`status.${status}`)}</span>
              <span className="font-semibold">{formatNumber(count)}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
