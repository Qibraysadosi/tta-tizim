import type { TooltipContentProps } from "recharts";
import { t } from "@/i18n";
import { formatNumber } from "@/lib/format";
import { type ChartProps, colourOf, xLabelLong } from "./model";

interface ChartTooltipProps extends TooltipContentProps {
  chart: ChartProps;
  /** Adds the sum of all series: for stacked bars. */
  showTotal?: boolean;
}

export function ChartTooltip({ active, label, chart, showTotal = false }: ChartTooltipProps) {
  const { points, series, xKind, format = formatNumber } = chart;
  const point = points.find(({ x }) => x === label);
  if (!active || !point) return null;
  const total = series.reduce((sum, { key }) => sum + (point.values[key] ?? 0), 0);

  return (
    <div className="rounded-control border border-rule bg-raised px-3 py-2 text-small shadow-float">
      <p className="mb-1 whitespace-nowrap text-ink-3">{xLabelLong(point.x, xKind)}</p>
      <table>
        <tbody>
          {series.map(({ key, name }, index) => (
            <tr key={key}>
              <td className="pr-2">
                <span className="block h-0.5 w-3 rounded-full" style={{ backgroundColor: colourOf(series, index) }} />
              </td>
              <td className="pr-4 text-ink-2">{name}</td>
              <td className="whitespace-nowrap text-right font-semibold">{format(point.values[key] ?? null)}</td>
            </tr>
          ))}
          {showTotal && (
            <tr>
              <td />
              <td className="pr-4 text-ink-2">{t("chart.total")}</td>
              <td className="whitespace-nowrap text-right font-semibold">{format(total)}</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
