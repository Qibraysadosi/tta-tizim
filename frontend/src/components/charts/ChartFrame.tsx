import { type ReactNode, Suspense, useState } from "react";
import { Icon } from "@/components/ui/icons";
import { Skeleton } from "@/components/ui/Skeleton";
import { t } from "@/i18n";
import { formatNumber } from "@/lib/format";
import { type ChartProps, colourOf, foldDays, hasData, summarize, xLabelLong } from "./model";

interface ChartFrameProps {
  /** Shape of the mark, repeated in the legend. */
  mark: "line" | "bar";
  chart: ChartProps;
  /** Draws the plot itself; the points of a long period are already added up. */
  children: (chart: ChartProps) => ReactNode;
}

/** Same height for the plot, its placeholder and the empty state: the page does not jump. */
const PLOT = "h-56 lg:h-64";

/** Fewer points make no line: one day would be a dot in an empty field. The figures themselves say more. */
const LEAST_POINTS = 3;

/** Everything around a plot: legend, empty state, spoken summary and the same figures as a table. */
export function ChartFrame({ mark, chart: given, children }: ChartFrameProps) {
  const [isTable, setTable] = useState(false);
  const { points, step } = foldDays(given);
  const note = step === "day" ? null : t(`chart.by_${step}`);
  const chart = { ...given, points, label: note ? `${given.label}, ${note}` : given.label };
  if (!hasData(chart)) {
    return <p className={`flex items-center justify-center text-ink-3 ${PLOT}`}>{t("chart.empty")}</p>;
  }
  if (mark === "line" && points.length < LEAST_POINTS) return <ChartTable {...chart} />;
  return (
    <figure>
      {note && <p className="mb-1.5 text-small text-ink-3">{note}</p>}
      {chart.series.length > 1 && <Legend mark={mark} series={chart.series} />}
      {isTable ? (
        <ChartTable {...chart} />
      ) : (
        <div role="group" aria-label={summarize(chart)} className={PLOT}>
          <Suspense fallback={<Skeleton className="h-full w-full" />}>{children(chart)}</Suspense>
        </div>
      )}
      {/* The button is 44 px high for a finger, but overlaps the padding of the card and takes little room */}
      <div className="-mb-4 -mt-1 flex justify-end lg:-mb-3 lg:mt-0">
        <button
          type="button"
          onClick={() => setTable(!isTable)}
          className="-mr-2 flex min-h-11 items-center gap-1.5 rounded-control px-2 text-small font-medium text-ink-2 hover:text-ink lg:min-h-9"
        >
          <Icon name={isTable ? "chart" : "tabel"} className="size-4" />
          {t(isTable ? "chart.as_chart" : "chart.as_table")}
        </button>
      </div>
    </figure>
  );
}

function Legend({ mark, series }: Pick<ChartFrameProps, "mark"> & Pick<ChartProps, "series">) {
  return (
    <ul className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-small text-ink-2">
      {series.map(({ key, name }, index) => (
        <li key={key} className="flex items-center gap-1.5">
          <span
            className={mark === "line" ? "h-0.5 w-3.5 rounded-full" : "size-2.5 rounded-[2px]"}
            style={{ backgroundColor: colourOf(series, index) }}
          />
          {name}
        </li>
      ))}
    </ul>
  );
}

function ChartTable({ label, series, points, xKind, format = formatNumber }: ChartProps) {
  return (
    <div className="max-h-72 overflow-auto rounded-control border border-rule" role="region" aria-label={label} tabIndex={0}>
      <table className="w-full text-small">
        <thead>
          <tr>
            <th scope="col" className="sticky top-0 bg-sunken px-3 py-2 text-left font-medium text-ink-3">
              {xKind === "text" ? "" : t(points[0]?.to === undefined ? "chart.day" : "filter.period")}
            </th>
            {series.map(({ key, name }) => (
              <th key={key} scope="col" className="sticky top-0 bg-sunken px-3 py-2 text-right font-medium text-ink-3">
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {points.map((point) => (
            <tr key={point.x} className="border-t border-rule">
              <th scope="row" className="whitespace-nowrap px-3 py-1.5 text-left font-normal">
                {xLabelLong(point, xKind)}
              </th>
              {series.map(({ key }) => (
                <td key={key} className="px-3 py-1.5 text-right font-medium">
                  {format(point.values[key] ?? null)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
