import { Area, AreaChart, CartesianGrid, type DotItemDotProps, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartTooltip } from "./ChartTooltip";
import { type ChartProps, colourOf } from "./model";
import { GRID, MARGIN, TOOLTIP, valueOf, xAxis, Y_AXIS } from "./plot-parts";

/**
 * Marks the newest value: it is the one people look for, and it ties the line to the figure above it. A value between
 * two days without data gets a small dot, because no line leads to it.
 */
function Dot({ cx, cy, index, points, stroke }: DotItemDotProps) {
  const isKnown = (at: number) => typeof points[at]?.y === "number";
  if (!isKnown(index)) return <g />;
  const isNewest = points.slice(index + 1).every((point) => point.y === null);
  if (isNewest) return <circle cx={cx} cy={cy} r={4} fill={stroke} stroke="var(--sheet)" strokeWidth={2} />;
  return isKnown(index - 1) || isKnown(index + 1) ? <g /> : <circle cx={cx} cy={cy} r={2} fill={stroke} />;
}

export default function LinePlot(chart: ChartProps) {
  const { series, points, xKind } = chart;
  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={[...points]} margin={MARGIN}>
        <CartesianGrid {...GRID} />
        <XAxis {...xAxis(xKind)} />
        <YAxis {...Y_AXIS} />
        <Tooltip
          {...TOOLTIP}
          cursor={{ stroke: "var(--ink-3)", strokeWidth: 1 }}
          content={(props) => <ChartTooltip {...props} chart={chart} />}
        />
        {series.map(({ key, name }, index) => {
          const colour = colourOf(series, index);
          return (
            <Area
              key={key}
              name={name}
              dataKey={valueOf(key)}
              type="linear"
              stroke={colour}
              strokeWidth={2}
              strokeLinejoin="round"
              strokeLinecap="round"
              // A light wash under a single line; several washes on top of each other would hide the lines.
              fill={series.length === 1 ? colour : "none"}
              fillOpacity={0.1}
              dot={Dot}
              activeDot={{ r: 5, fill: colour, stroke: "var(--sheet)", strokeWidth: 2 }}
              isAnimationActive={false}
            />
          );
        })}
      </AreaChart>
    </ResponsiveContainer>
  );
}
