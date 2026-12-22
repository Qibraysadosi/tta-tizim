/** Settings that all Recharts plots share: the same axes, grid and tooltip behaviour. */
import { formatCompact } from "@/lib/format";
import { type ChartPoint, type ChartProps, xLabel } from "./model";

const TICK = { fill: "var(--ink-3)", fontSize: 12 };

export const GRID = { vertical: false, stroke: "var(--rule)" } as const;

export const MARGIN = { top: 8, right: 8, bottom: 0, left: 0 };

export const xAxis = (kind: ChartProps["xKind"]) =>
  ({
    dataKey: "x",
    tickFormatter: (x: string) => xLabel(x, kind),
    tick: TICK,
    tickLine: false,
    tickMargin: 8,
    axisLine: { stroke: "var(--rule-strong)" },
    // Even steps counted back from the newest day, which always keeps its label
    interval: "equidistantPreserveEnd",
    minTickGap: 16,
  }) as const;

export const Y_AXIS = {
  width: "auto",
  tick: TICK,
  tickFormatter: (value: number) => formatCompact(value),
  tickLine: false,
  axisLine: false,
  tickCount: 4,
  // Steps of 1, 2 or 5: 0, 50, 100 and not 0, 45, 90
  niceTicks: "snap125",
  allowDecimals: false,
} as const;

/** Reads one value of a point; Recharts takes it instead of a plain field name. */
export const valueOf = (key: string) => (point: ChartPoint) => point.values[key] ?? null;

/** Pinned to the top of the plot: under a finger the reader would not see it. */
export const TOOLTIP = { position: { y: 0 }, isAnimationActive: false, allowEscapeViewBox: { x: false, y: true } };
