import type { ReactNode } from "react";
import { Icon } from "@/components/ui/icons";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { formatNumber, formatPercent } from "@/lib/format";

export interface FunnelStage {
  key: string;
  name: string;
  /** People who reached this stage or a later one, so that no stage exceeds the one before it. */
  value: number | null;
  /** Small line under the bar, for example how many of them carry the mark of this very stage. */
  note?: ReactNode;
  /** What happened on the way to this stage, when "64% o'tdi" would say it badly. */
  step?: string;
  /** The step that deserves attention, one per chart: its line and what was lost there change colour. */
  isWeakest?: boolean;
}

/** null when it cannot be calculated: an unknown figure or an empty previous stage. */
const ratio = (part: number | null, whole: number | null | undefined) =>
  part === null || !whole ? null : part / whole;

/**
 * Stages from the first contact to the end of the course. The pale end of a bar is what was lost on the way from
 * the previous stage; the line between two bars says which share passed on. A stage that cannot be told is a dash.
 */
export function FunnelChart({ label, stages }: { label: string; stages: readonly FunnelStage[] }) {
  const start = stages[0]?.value ?? null;
  if (!start) return <p className="py-6 text-center text-ink-3">{t("chart.empty")}</p>;
  const width = (value: number | null) => `${Math.min(1, ratio(value, start) ?? 0) * 100}%`;

  return (
    <ol aria-label={label}>
      {stages.map(({ key, name, value, note, step, isWeakest = false }, index) => {
        const previous = stages[index - 1];
        // After a stage that nobody can tell there is nothing to say about the way from there
        const hasStep = value !== null && ratio(value, previous?.value) !== null;
        return (
          <li key={key} className={cx(previous && !hasStep && "pt-3")}>
            {previous && hasStep && (
              <p className={cx("flex items-center gap-1 py-1.5 text-small", isWeakest ? "font-semibold text-warn" : "text-ink-2")}>
                <Icon name="arrow-down" className={cx("size-3.5", !isWeakest && "text-ink-3")} strokeWidth={2.25} />
                {step ?? t("funnel.passed", { percent: formatPercent(ratio(value, previous.value)) })}
              </p>
            )}
            <div className="flex items-baseline gap-3">
              <span className="min-w-0 flex-1 font-medium">{name}</span>
              {/* For the second stage it would repeat the line above */}
              {index > 1 && value !== null && (
                <span className="text-small text-ink-3">
                  {t("funnel.from_start", { percent: formatPercent(ratio(value, start)) })}
                </span>
              )}
              <span className="text-lead font-semibold">{formatNumber(value)}</span>
            </div>
            {value !== null && (
              <div className="relative mt-1 h-5">
                {previous && (
                  <span
                    className={cx("absolute inset-y-0 left-0 rounded-r-mark", isWeakest ? "bg-warn-soft" : "bg-accent-soft")}
                    style={{ width: width(previous.value) }}
                  />
                )}
                <span
                  className="absolute inset-y-0 left-0 min-w-[2px] rounded-r-mark bg-accent"
                  style={{ width: width(value) }}
                />
              </div>
            )}
            {note && <p className="pt-1 text-small text-ink-3">{note}</p>}
          </li>
        );
      })}
    </ol>
  );
}
