import { lazy } from "react";
import { ChartFrame } from "./ChartFrame";
import type { ChartProps } from "./model";

const BarPlot = lazy(() => import("./BarPlot"));

/** Totals per day (or other label) and what they consist of. With one series: plain columns. */
export function StackedBars({ isSummable = true, ...props }: ChartProps) {
  return (
    <ChartFrame mark="bar" chart={{ ...props, isSummable }}>
      {(chart) => <BarPlot {...chart} />}
    </ChartFrame>
  );
}
