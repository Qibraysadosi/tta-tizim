import { useState } from "react";
import { CONTEXT_COLOUR } from "@/components/charts/model";
import { StackedBars } from "@/components/charts/StackedBars";
import { Card } from "@/components/ui/Card";
import { Segmented } from "@/components/ui/Segmented";
import { t } from "@/i18n";
import { STATUS_MARK } from "@/lib/statuses";
import type { DayCount } from "./figures";

/** Leads of a day, and those of them that are "keladi"; null as long as the answers of that day are not loaded. */
export interface DayResult extends DayCount {
  keladi: number | null;
}

const LENGTHS = { "7d": 7, "30d": 30 } as const;

const SERIES = [
  { key: "keladi", name: t("status.keladi"), colour: STATUS_MARK.keladi },
  { key: "rest", name: t("home.chart_rest"), colour: CONTEXT_COLOUR },
];

/** Bars, not a line: the last day is still going on, and a line falling to it would look like bad news. */
export function DailyChart({ title, days }: { title: string; days: readonly DayResult[] }) {
  const [length, setLength] = useState<keyof typeof LENGTHS>("30d");
  const isResultKnown = days.some(({ keladi }) => keladi !== null);
  return (
    <Card
      title={title}
      actions={
        <Segmented
          label={t("home.chart_days")}
          value={length}
          onChange={setLength}
          options={[
            { value: "7d", label: t("period.7d") },
            { value: "30d", label: t("period.30d") },
          ]}
        />
      }
    >
      <StackedBars
        label={title}
        series={isResultKnown ? SERIES : [{ key: "rest", name: title }]}
        points={days
          .slice(-LENGTHS[length])
          .map(({ day, count, keladi }) => ({ x: day, values: { keladi, rest: count - (keladi ?? 0) } }))}
      />
    </Card>
  );
}
