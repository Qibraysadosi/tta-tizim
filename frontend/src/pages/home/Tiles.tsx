import type { Schema } from "@/api/types";
import { StatTile, TileGrid } from "@/components/ui/StatTile";
import { useOpenLink } from "@/hooks/useOpenLink";
import { useToday } from "@/hooks/useToday";
import { t } from "@/i18n";
import { addDays, type Day } from "@/lib/dates";
import type { Period } from "@/lib/filters";
import { formatNumber, formatPercent, formatWorkTime } from "@/lib/format";
import { describeCost, describeVoucher } from "./describe";
import { type FirstFigure, nameFigure } from "./figures";

type Overview = Schema<"Overview">;

/** "Shu hafta ishlov berildi": the period opens the name of a figure. */
const capitalise = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

/** Parameters of a list that shows one day. */
function onDay(day: Day, now: Day): Record<string, string> {
  if (day === now) return { period: "today" };
  if (day === addDays(now, -1)) return { period: "yesterday" };
  return { period: "custom", from: day, to: day };
}

interface FirstTileProps {
  subject: "leads_of" | "work_of";
  figure: FirstFigure;
  /** Counts of the last days up to the figure, drawn beside it. */
  trend: readonly number[];
  yesterday: number | null;
  asOf: string | null;
  /** The same count for the chosen period, for the line below; left out when a tile of its own shows it. */
  inPeriod?: string | null;
  /** The list behind the figure. */
  to: (parameters: Record<string, string>) => string | undefined;
}

/**
 * The one figure the page starts with. No percentages here: at nine in the morning today is always "90% less" than
 * the whole of yesterday.
 */
function FirstTile({ subject, figure, trend, yesterday, asOf, inPeriod, to }: FirstTileProps) {
  const now = useToday();
  const notes = [
    figure.isToday ? yesterday !== null && t("home.yesterday", { count: yesterday }) : t("home.today_not_loaded"),
    inPeriod,
  ];
  return (
    <StatTile
      size="lead"
      label={nameFigure(subject, figure, asOf, now)}
      value={formatNumber(figure.count)}
      trend={trend}
      note={notes.filter(Boolean).join(", ")}
      to={to(onDay(figure.day, now))}
    />
  );
}

function VoucherTile({ tile, to }: { tile: Schema<"CoverageTile">; to?: string }) {
  return (
    <StatTile
      label={t("home.voucher")}
      value={formatPercent(tile.value)}
      note={describeVoucher(tile)}
      to={to}
    />
  );
}

interface TilesProps {
  overview: Overview;
  period: Period;
  figure: FirstFigure;
  trend: readonly number[];
}

/** The figures of TZ 4.8 in its order: the two in one row belong together. */
export function OverviewTiles({ overview, period, figure, trend }: TilesProps) {
  const link = useOpenLink();
  const { tiles } = overview;
  const { neglected, not_admitted: notAdmitted, week_keladi: keladi } = tiles;
  // "Bugun" and "Kecha" are in the tile anyway
  const isRepeated = period === "today" || period === "yesterday";
  return (
    <TileGrid>
      <FirstTile
        subject="leads_of"
        figure={figure}
        trend={trend}
        yesterday={tiles.today_leads.previous}
        asOf={overview.as_of}
        inPeriod={
          tiles.leads.value !== null && !isRepeated
            ? t("home.in_period", { period: t(`in_period.${period}`), count: tiles.leads.value })
            : null
        }
        to={(day) => link("/lidlar", day)}
      />
      <StatTile
        label={t("home.processed")}
        value={formatPercent(tiles.processed_share.value)}
        delta={{ value: tiles.processed_share.change, kind: "points", goodWhen: "none" }}
        to={link("/operatorlar")}
      />
      <StatTile
        label={t("home.neglected")}
        value={formatNumber(neglected.count)}
        tone={neglected.count ? "warning" : undefined}
        note={neglected.count !== null && t("home.neglected_of", { period: t(`in_period.${period}`) })}
        to={link("/lidlar", { neglected: "true" })}
      />
      <StatTile
        label={t("home.week_keladi")}
        value={formatNumber(keladi.value)}
        note={keladi.previous !== null && t("home.week_keladi_of", { count: keladi.previous })}
        to={link("/lidlar", { period: "this_week", status: "keladi" })}
      />
      <VoucherTile tile={tiles.voucher_coverage} to={link("/vaucher")} />
      <StatTile
        label={t("home.not_admitted")}
        value={formatNumber(notAdmitted)}
        tone={notAdmitted ? "attention" : undefined}
        note={notAdmitted === null && t("home.attendance_not_loaded")}
        to={link("/guruhlar", { mark: "not_admitted" })}
      />
      {tiles.cost_per_lead && (
        <StatTile
          label={t("home.cost_per_lead")}
          {...describeCost(tiles.cost_per_lead, overview.period)}
          to={link("/reklama")}
        />
      )}
    </TileGrid>
  );
}

/**
 * The same place for one operator, or for the chosen ones: what they did, by the day of the work. Shares and
 * neglected leads say nothing here, because a lead that nobody has touched belongs to no operator.
 */
export function WorkTiles({ overview, work, period, figure, trend }: TilesProps & { work: Schema<"OperatorWork"> }) {
  const link = useOpenLink();
  return (
    <TileGrid>
      <FirstTile
        subject="work_of"
        figure={figure}
        trend={trend}
        yesterday={work.today.previous}
        asOf={overview.as_of}
        to={(day) => link("/lidlar", { ...day, by: "work" })}
      />
      <StatTile
        label={capitalise(t("home.work_period", { period: t(`in_period.${period}`) }))}
        value={formatNumber(work.handled.value)}
        delta={{ value: work.handled.change, goodWhen: "none" }}
        to={link("/lidlar", { by: "work" })}
      />
      <StatTile
        label={t("home.week_keladi")}
        value={formatNumber(work.week_keladi.value)}
        note={work.week_keladi.previous !== null && t("home.week_ago", { count: work.week_keladi.previous })}
        to={link("/operatorlar", { period: "this_week" })}
      />
      <StatTile
        label={t("home.answer_time")}
        value={formatWorkTime(work.period?.response.working.average)}
        note={work.period && t("home.answer_time_note")}
        to={link("/operatorlar")}
      />
      {/* No link: the page behind it cannot be narrowed to the leads of an operator and would show other numbers */}
      <VoucherTile tile={overview.tiles.voucher_coverage} />
    </TileGrid>
  );
}
