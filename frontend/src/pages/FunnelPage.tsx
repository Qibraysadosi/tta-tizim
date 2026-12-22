import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { FilterBar } from "@/components/filters/FilterBar";
import { Page } from "@/components/layout/Page";
import { Card } from "@/components/ui/Card";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { NoRows, QueryCards } from "@/components/ui/states";
import { useFilters } from "@/hooks/useFilters";
import { usePageParams } from "@/hooks/usePageParams";
import { t } from "@/i18n";
import { countActive } from "@/lib/filters";
import { FunnelComparison } from "./funnel/FunnelComparison";
import { FunnelStages } from "./funnel/FunnelStages";
import { type Grouping, GROUPINGS } from "./funnel/stages";

const FIELDS = ["course", "district", "source"] as const;

export default function FunnelPage() {
  const filters = useFilters(FIELDS);
  const [params, change] = usePageParams();
  // The funnel of a single course is compared by district: by course there would be only one row.
  const usual: Grouping = filters.ids.course.length === 1 ? "district" : "course";
  const by = GROUPINGS.find((grouping) => grouping === params.get("group_by")) ?? usual;

  // The comparison asks a question of its own: another one must not make the chart wait.
  const query = useApiQuery<Schema<"Funnel">>(`/api/funnel?${filters.queryString}`);
  const isEmpty = query.data !== undefined && !query.data.stages[0]?.count;

  return (
    <Page title={t("nav.funnel")}>
      <FilterBar fields={FIELDS} />
      <StaleBanner kinds={["telegram", "voucher"]} />
      {isEmpty ? (
        <Card>
          <NoRows source="telegram" onClear={countActive(filters, FIELDS) > 0 ? filters.clear : undefined} />
        </Card>
      ) : (
        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-3 lg:gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,4fr)]">
          <QueryCards query={query}>{({ stages }) => <FunnelStages stages={stages} />}</QueryCards>
          <FunnelComparison
            queryString={filters.queryString}
            by={by}
            onByChange={(next) => change({ group_by: next })}
          />
        </div>
      )}
    </Page>
  );
}
