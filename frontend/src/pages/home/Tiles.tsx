import { useMeta } from "@/api/meta";
import type { Schema } from "@/api/types";
import { StatTile, TileGrid } from "@/components/ui/StatTile";
import { useOpenLink } from "@/hooks/useOpenLink";
import { useToday } from "@/hooks/useToday";
import { t } from "@/i18n";
import { addDays, type Day } from "@/lib/dates";
import type { Period } from "@/lib/filters";
import { formatNumber, formatPercent, formatWorkTime } from "@/lib/format";
import {
  comparedTo,
  describeAnswers,
  describeCost,
  describeNeglected,
  describePrevious,
  describeVoucher,
} from "./describe";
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
  today: Schema<"CountTile">;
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
function FirstTile({ subject, figure, trend, today, asOf, inPeriod, to }: FirstTileProps) {
  const now = useToday();
  const notes = [figure.isToday ? describePrevious(today, "yesterday") : t("home.today_not_loaded"), inPeriod];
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
      note={describeVoucher(tile, to !== undefined)}
      to={to}
    />
  );
}

/** Why the figures about calls are missing; undefined when they are not: see `has_work` of the API. */
const useNoWork = () => (useMeta().data?.has_work === false ? t("home.work_not_loaded") : undefined);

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
  const { neglected, not_admitted: notAdmitted, week_keladi: keladi, processed_share: processed } = tiles;
  const noWork = useNoWork();
  const answers = describeAnswers(overview);
  const weekAgo = describePrevious(keladi, "week_ago");
  // "Bugun" and "Kecha" are in the tile anyway
  const isRepeated = period === "today" || period === "yesterday";
  return (
    <TileGrid>
      <FirstTile
        subject="leads_of"
        figure={figure}
        trend={trend}
        today={tiles.today_leads}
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
        value={formatPercent(processed.value)}
        note={noWork ?? answers}
        delta={{ value: processed.change, kind: "points", goodWhen: "none", comparedTo: comparedTo(processed) }}
        to={link("/operatorlar")}
      />
      <StatTile
        label={t("home.neglected")}
        value={formatNumber(neglected.count)}
        tone={neglected.count ? "warning" : undefined}
        note={noWork ?? describeNeglected(neglected, t(`in_period.${period}`), answers)}
        // Without the work of the operators the list behind it would be empty, as if everybody had been answered
        to={noWork ? undefined : link("/lidlar", { neglected: "true" })}
      />
      <StatTile
        label={t("home.week_keladi")}
        value={formatNumber(keladi.value)}
        note={noWork ?? (keladi.value === null ? answers : weekAgo && t("home.week_keladi_of", { before: weekAgo }))}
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
  const noWork = useNoWork();
  return (
    <TileGrid>
      <FirstTile
        subject="work_of"
        figure={figure}
        trend={trend}
        today={work.today}
        asOf={overview.as_of}
        to={(day) => link("/lidlar", { ...day, by: "work" })}
      />
      <StatTile
        label={capitalise(t("home.work_period", { period: t(`in_period.${period}`) }))}
        value={formatNumber(work.handled.value)}
        note={noWork}
        delta={{ value: work.handled.change, goodWhen: "none", comparedTo: comparedTo(work.handled) }}
        to={link("/lidlar", { by: "work" })}
      />
      <StatTile
        label={t("home.week_keladi")}
        value={formatNumber(work.week_keladi.value)}
        note={noWork ?? describePrevious(work.week_keladi, "week_ago")}
        to={link("/operatorlar", { period: "this_week" })}
      />
      <StatTile
        label={t("home.answer_time")}
        value={formatWorkTime(work.period?.response.working.average)}
        note={work.period && t("home.answer_time_note")}
        to={link("/operatorlar")}
      />
      <VoucherTile tile={overview.tiles.voucher_coverage} to={link("/vaucher")} />
    </TileGrid>
  );
}
