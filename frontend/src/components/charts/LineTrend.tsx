import { lazy } from "react";
import { ChartFrame } from "./ChartFrame";
import type { ChartProps } from "./model";

// Recharts is larger than the rest of the panel, so it is loaded after the figures are on the screen.
const LinePlot = lazy(() => import("./LinePlot"));

/** Change over time: one line with a light wash, or several lines to compare. */
export function LineTrend(chart: ChartProps) {
  return (
    <ChartFrame mark="line" {...chart}>
      <LinePlot {...chart} />
    </ChartFrame>
  );
}
