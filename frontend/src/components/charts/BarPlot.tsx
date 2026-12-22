import { Bar, BarChart, type BarShapeProps, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartTooltip } from "./ChartTooltip";
import { type ChartPoint, type ChartProps, type ChartSeries, colourOf } from "./model";
import { GRID, MARGIN, TOOLTIP, valueOf, xAxis, Y_AXIS } from "./plot-parts";

const GAP = 2;
const RADIUS = 3;

/** In a thinner bar the gaps would be as large as the parts and turn it into a dotted line. */
const THIN = 6;

/** One part of a stacked bar: a gap of 2 px above it separates it from the next, the topmost part is rounded. */
function segment(series: readonly ChartSeries[], index: number) {
  const above = series.slice(index + 1);
  return function Segment({ x, y, width, height, payload }: BarShapeProps) {
    if (!height || height <= 0) return <g />;
    const values = (payload as ChartPoint).values;
    const isTop = above.every(({ key }) => !values[key]);
    const top = isTop || width < THIN ? y : y + GAP;
    const bottom = y + height;
    // A part too small for the gap still gets a visible line.
    const start = Math.min(top, bottom - 1);
    const radius = isTop ? Math.min(RADIUS, (bottom - start) / 2, width / 2) : 0;
    return (
      <path
        d={`M${x} ${bottom}V${start + radius}q0 ${-radius} ${radius} ${-radius}h${width - 2 * radius}q${radius} 0 ${radius} ${radius}V${bottom}z`}
        fill={colourOf(series, index)}
      />
    );
  };
}

export default function BarPlot(chart: ChartProps) {
  const { series, points, xKind } = chart;
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={[...points]} margin={MARGIN} barCategoryGap="22%">
        <CartesianGrid {...GRID} />
        <XAxis {...xAxis(xKind)} />
        <YAxis {...Y_AXIS} />
        <Tooltip
          {...TOOLTIP}
          cursor={{ fill: "var(--sunken)" }}
          content={(props) => <ChartTooltip {...props} chart={chart} showTotal={series.length > 1} />}
        />
        {series.map(({ key, name }, index) => (
          <Bar
            key={key}
            name={name}
            dataKey={valueOf(key)}
            stackId="all"
            maxBarSize={36}
            shape={segment(series, index)}
            isAnimationActive={false}
          />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}
