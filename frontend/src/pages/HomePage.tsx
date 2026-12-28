import type { ReactNode } from "react";
import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { FilterBar } from "@/components/filters/FilterBar";
import { Page } from "@/components/layout/Page";
import { Card } from "@/components/ui/Card";
import { ImportStrip, StripText } from "@/components/ui/ImportStrip";
import { Skeleton } from "@/components/ui/Skeleton";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { NoData, QueryCards } from "@/components/ui/states";
import { StatusStrip } from "@/components/ui/StatusStrip";
import { useCan } from "@/hooks/useAuth";
import { useFilters } from "@/hooks/useFilters";
import { useOpenLink } from "@/hooks/useOpenLink";
import { useToday } from "@/hooks/useToday";
import { t } from "@/i18n";
import { toTashkent } from "@/lib/dates";
import { FILTER_FIELDS, type Period } from "@/lib/filters";
import { formatDateTime, formatPeriod } from "@/lib/format";
import { Alerts } from "./home/Alerts";
import { DailyChart, type DayResult } from "./home/DailyChart";
import { DataQuality } from "./home/DataQuality";
import type { Alert } from "./home/describe";
import { firstFigure, knownDays, leadsToday } from "./home/figures";
import { OverviewTiles, WorkTiles } from "./home/Tiles";
import { TopGroups } from "./home/TopGroups";

type Overview = Schema<"Overview">;

const Stack = ({ children }: { children: ReactNode }) => <div className="flex flex-col gap-3 lg:gap-5">{children}</div>;

/** The answer to "what is going on?" for somebody who has one minute (TZ 1.1). */
export default function HomePage() {
  const { queryString, period } = useFilters(FILTER_FIELDS);
  const query = useApiQuery<Overview>(`/api/overview?${queryString}`);
  const canSeeAll = useCan()("all:view");
  return (
    <Page title={t("nav.home")}>
      <FilterBar fields={FILTER_FIELDS} />
      {/* Others find old and missing files among the alerts */}
      {!canSeeAll && <StaleBanner kinds={["telegram"]} />}
      <QueryCards query={query} loading={<HomeSkeleton />}>
        {(overview) => <HomeContent overview={overview} period={period} />}
      </QueryCards>
    </Page>
  );
}

interface ContentProps {
  overview: Overview;
  period: Period;
}

function HomeContent({ overview, period }: ContentProps) {
  if (overview.as_of !== null) {
    return (
      <Stack>
        {overview.tiles.leads.value === null && <NothingArrived period={overview.period} asOf={overview.as_of} />}
        {overview.work ? (
          <WorkContent overview={overview} work={overview.work} period={period} />
        ) : (
          <OverviewContent overview={overview} period={period} />
        )}
      </Stack>
    );
  }
  return (
    <Stack>
      <Card>
        <NoData source="telegram" />
      </Card>
      {overview.alerts.length > 0 && <AlertCard alerts={overview.alerts} />}
    </Stack>
  );
}

/** Why most figures below are dashes: the data end before the chosen days, or have a hole there. */
function NothingArrived({ period, asOf }: { period: Schema<"Period">; asOf: string }) {
  const days = formatPeriod(period.first_day, period.last_day);
  const isLater = toTashkent(new Date(asOf)).day < period.first_day;
  return (
    <ImportStrip>
      <StripText>
        {isLater
          ? t("home.period_not_loaded", { days, moment: formatDateTime(asOf).toLowerCase() })
          : t("home.period_empty", { days })}
      </StripText>
    </ImportStrip>
  );
}

const AlertCard = ({ alerts }: { alerts: readonly Alert[] }) => (
  <Card title={t("home.alerts")} flush>
    <Alerts alerts={alerts} />
  </Card>
);

/** Days beside the first figure. */
const TREND_DAYS = 14;

/** The figure the page starts with, the line beside it and the chart below: all end with the last known day. */
function useKnownDays(today: number | null, days: readonly DayResult[]) {
  const figure = firstFigure(today, days, useToday());
  const known = knownDays(days, figure);
  return { figure, known, trend: known.slice(-TREND_DAYS).map(({ count }) => count) };
}

function OverviewContent({ overview, period }: ContentProps) {
  const link = useOpenLink();
  const { tiles, series, statuses, alerts } = overview;
  const { known, ...first } = useKnownDays(
    leadsToday(tiles.today_leads.value, overview.as_of, useToday()),
    series.map(({ day, leads, keladi }) => ({ day, count: leads, keladi })),
  );
  return (
    <Stack>
      <OverviewTiles overview={overview} period={period} {...first} />
      <div className="grid gap-3 lg:grid-cols-[2fr_3fr] lg:gap-5">
        <AlertCard alerts={alerts} />
        <DailyChart title={t("home.chart")} days={known} />
      </div>
      {statuses && tiles.leads.value !== null && (
        <Card
          title={t("home.results")}
          note={t("home.results_of", {
            period: t(`in_period.${period}`),
            count: tiles.leads.value,
            persons: tiles.leads.persons ?? 0,
          })}
        >
          <StatusStrip counts={statuses} legend linkTo={(status) => link("/lidlar", { status })} />
        </Card>
      )}
      {/* Two cards side by side on the wide layout; when one is not needed, the other takes its room */}
      {tiles.leads.value !== null && (
        <div className="grid gap-3 lg:auto-cols-fr lg:grid-flow-col lg:gap-5">
          <TopGroups by="course" />
          <TopGroups by="district" />
        </div>
      )}
      {tiles.leads.value !== null && <DataQuality />}
    </Stack>
  );
}

/** What an operator sees, and everybody else after choosing an operator in the filters. */
function WorkContent({ overview, work, period }: ContentProps & { work: Schema<"OperatorWork"> }) {
  const { known, ...first } = useKnownDays(
    work.today.value,
    work.series.map(({ day, handled, statuses }) => ({ day, count: handled, keladi: statuses.keladi })),
  );
  return (
    <Stack>
      <WorkTiles overview={overview} work={work} period={period} {...first} />
      {overview.alerts.length > 0 && <AlertCard alerts={overview.alerts} />}
      {work.period && (
        <Card
          title={t("home.results")}
          note={t("home.results_of_work", { period: t(`in_period.${period}`), count: work.period.handled })}
        >
          <StatusStrip counts={work.period.statuses} legend />
        </Card>
      )}
      <DailyChart title={t("home.chart_work")} days={known} />
    </Stack>
  );
}

/** Places of the figures, so that nothing jumps when they arrive. */
function HomeSkeleton() {
  return (
    <div role="status" className="-mt-2">
      <span className="sr-only">{t("action.loading")}</span>
      <div className="grid grid-cols-2 lg:grid-cols-4">
        <div className="col-span-2 space-y-3 px-4 py-4 lg:px-5">
          <Skeleton className="h-3.5 w-1/3" />
          <Skeleton className="h-14 w-1/4" />
          <Skeleton className="h-3.5 w-1/2" />
        </div>
        {Array.from({ length: 6 }, (_, index) => (
          <div key={index} className="space-y-3 border-t border-rule px-4 py-4 lg:px-5">
            <Skeleton className="h-3.5 w-2/3" />
            <Skeleton className="h-7 w-1/2" />
            <Skeleton className="h-3.5 w-3/4" />
          </div>
        ))}
      </div>
    </div>
  );
}
