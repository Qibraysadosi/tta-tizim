import { t } from "@/i18n";
import { type Day, daysBetween } from "@/lib/dates";
import { formatDayShort, formatDayWithWeekday, formatNumber, formatPeriod } from "@/lib/format";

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
  /** Last day, when the values of several days are added up; see `foldDays`. */
  to?: Day;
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
  /**
   * Whether the values of several days can be added up: counts and sums can, averages and shares cannot. A long period
   * is then drawn by weeks or months. Bars take it for granted, lines do not.
   */
  isSummable?: boolean;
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

export function xLabelLong({ x, to }: ChartPoint, kind: ChartProps["xKind"]): string {
  if (kind === "text") return x;
  return to === undefined ? formatDayWithWeekday(x) : formatPeriod(x, to);
}

/** On a phone more marks than this cannot be told apart. */
const MOST_POINTS = 45;

/** Days, weeks or months: what one mark of the chart stands for. */
export type Step = "day" | "week" | "month";

/**
 * Adds up the days of a long period: by weeks, and beyond ten months by months. Weeks are counted back from the newest
 * day, so that the last mark, which everybody looks at, is a whole week and not the two days since Monday.
 */
export function foldDays({ points, xKind, isSummable }: ChartProps): { points: readonly ChartPoint[]; step: Step } {
  const newest = points.at(-1)?.x;
  if (!isSummable || xKind === "text" || newest === undefined || points.length <= MOST_POINTS) {
    return { points, step: "day" };
  }
  const step = points.length <= MOST_POINTS * 7 ? "week" : "month";
  const groups = new Map<string | number, ChartPoint[]>();
  for (const point of points) {
    const key = step === "week" ? Math.floor(daysBetween(point.x, newest) / 7) : point.x.slice(0, 7);
    groups.set(key, [...(groups.get(key) ?? []), point]);
  }
  return { points: [...groups.values()].map(addUp), step };
}

function addUp(days: readonly ChartPoint[]): ChartPoint {
  const values: Record<string, number | null> = {};
  for (const day of days) {
    for (const [key, value] of Object.entries(day.values)) {
      values[key] = value === null ? (values[key] ?? null) : (values[key] ?? 0) + value;
    }
  }
  return { x: days[0]?.x ?? "", to: days.at(-1)?.x, values };
}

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
