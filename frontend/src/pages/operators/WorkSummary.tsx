import type { Schema } from "@/api/types";
import { Card } from "@/components/ui/Card";
import { StatusStrip } from "@/components/ui/StatusStrip";
import { t } from "@/i18n";
import { formatNumber } from "@/lib/format";

interface WorkSummaryProps {
  work: Schema<"Work">;
  /** What else is worth a glance: comments, answer time. */
  note: string;
}

/** How much was done and how it ended. The names under the strip also explain the colours of everything below. */
export function WorkSummary({ work, note }: WorkSummaryProps) {
  return (
    <Card>
      <h2 className="flex flex-wrap items-baseline gap-x-2 lg:mt-1">
        <span className="text-figure font-semibold tracking-tight">{formatNumber(work.handled)}</span>{" "}
        <span className="text-lead font-semibold">{t("operators.handled_leads")}</span>
      </h2>
      <p className="text-small text-ink-3">{note}</p>
      <p className="mb-3.5 text-small text-ink-3">{t("operators.by_work_day")}</p>
      <StatusStrip counts={work.statuses} legend />
    </Card>
  );
}
