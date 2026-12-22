import { t } from "@/i18n";
import { formatDayShort, formatDayWithWeekday, formatNumber } from "@/lib/format";

export interface ChartSeries {
  /** Name of the value in `ChartPoint.values`. */
  key: string;
  name: string;
  /**
   * CSS colour. Left out, the series takes the palette colour of its place in the list, so give every series the
   * same place on every page. Statuses take `STATUS_MARK`, a comparison with the past `CONTEXT_COLOUR`.
   */
  colour?: string;
}

export interface ChartPoint {
  /** A day ("2026-12-22") or any other label, in the order of the axis. */
  x: string;
  /** null is "no data" and leaves a gap; it is never drawn as zero. */
  values: Readonly<Record<string, number | null>>;
}

export interface ChartProps {
  /** Says what the chart shows; read out together with a short summary. */
  label: string;
  series: readonly ChartSeries[];
  points: readonly ChartPoint[];
  /** `text` when `x` is not a day. */
  xKind?: "day" | "text";
  /** How values are written in the tooltip, the table and the summary. */
  format?: (value: number | null) => string;
}

/** For a series that only gives context, such as the previous period. */
export const CONTEXT_COLOUR = "var(--rule-strong)";

const PALETTE = [1, 2, 3, 4, 5, 6].map((slot) => `var(--series-${slot})`);

/** A single series is the subject itself and takes the action colour; several take the palette in fixed order. */
export function colourOf(series: readonly ChartSeries[], index: number): string {
  return series[index]?.colour ?? (series.length === 1 ? "var(--accent)" : (PALETTE[index] ?? "var(--series-other)"));
}

export function hasData({ series, points }: Pick<ChartProps, "series" | "points">): boolean {
  return points.some((point) => series.some(({ key }) => (point.values[key] ?? null) !== null));
}

export const xLabel = (x: string, kind: ChartProps["xKind"]) => (kind === "text" ? x : formatDayShort(x));
export const xLabelLong = (x: string, kind: ChartProps["xKind"]) => (kind === "text" ? x : formatDayWithWeekday(x));

/** The chart in a sentence per series, for people who do not see it. */
export function summarize({ label, series, points, format = formatNumber }: ChartProps): string {
  const sentences = series.flatMap(({ key, name }) => {
    const known = points.map((point) => point.values[key] ?? null).filter((value) => value !== null);
    const last = known.at(-1);
    if (last === undefined) return [];
    return t("chart.series_summary", {
      name,
      last: format(last),
      min: format(Math.min(...known)),
      max: format(Math.max(...known)),
    });
  });
  return [`${label}.`, ...(sentences.length > 0 ? sentences : [t("chart.empty")])].join(" ");
}
