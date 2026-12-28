import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { StackedBars } from "@/components/charts/StackedBars";
import { Card } from "@/components/ui/Card";
import { QueryView } from "@/components/ui/states";
import { t } from "@/i18n";
import { FILTER_FIELDS, type Filters, toQueryString } from "@/lib/filters";
import { formatPeriod } from "@/lib/format";
import { LEAD_STATUSES, STATUS_MARK } from "@/lib/statuses";
import { chartDays } from "./days";

const SERIES = LEAD_STATUSES.map((status) => ({
  key: status,
  name: t(`status.${status}`),
  colour: STATUS_MARK[status],
}));

/** What was done day by day, by the result of the calls. */
export function WorkChart({ filters }: { filters: Filters }) {
  const days = chartDays(filters);
  const query = useApiQuery<Schema<"OperatorsDaily">>(
    `/api/operators/daily?${toQueryString({ ...filters, ...days }, FILTER_FIELDS)}`,
  );
  return (
    <Card title={t("operators.chart")} note={formatPeriod(days.from, days.to)}>
      <QueryView query={query}>
        {({ total }) => (
          <>
            <StackedBars
              label={t("operators.chart")}
              series={SERIES}
              points={total.map(({ day, statuses }) => ({ x: day, values: { ...statuses } }))}
            />
            {/* The summary counts the same lead by its result, which was set on another day */}
            {total.some(({ statuses }) => statuses.none > 0) && (
              <p className="mt-3 text-small text-ink-3">{t("operators.chart_none")}</p>
            )}
          </>
        )}
      </QueryView>
    </Card>
  );
}
