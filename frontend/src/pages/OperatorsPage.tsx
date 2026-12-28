import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { Page } from "@/components/layout/Page";
import { Card } from "@/components/ui/Card";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { NoRows, QueryCards } from "@/components/ui/states";
import { useUser } from "@/hooks/useAuth";
import { useFilteredLink, useFilters } from "@/hooks/useFilters";
import { t } from "@/i18n";
import { countActive, FILTER_FIELDS } from "@/lib/filters";
import { formatWorkTime } from "@/lib/format";
import { AnswerSpeed } from "./operators/AnswerSpeed";
import { OperatorTable } from "./operators/OperatorTable";
import { OperatorWork } from "./operators/OperatorWork";
import { WorkChart } from "./operators/WorkChart";
import { WorkFilters } from "./operators/WorkFilters";
import { WorkSummary } from "./operators/WorkSummary";

/** Who called how many people and how it ended (TZ 1.1, question 2). An operator finds only the own work here. */
export default function OperatorsPage() {
  const { role, operator_id: ownId } = useUser();
  return (
    <Page title={t("nav.operators")}>{role === "operator" ? <OperatorWork operatorId={ownId} /> : <Everybody />}</Page>
  );
}

function Everybody() {
  const filters = useFilters(FILTER_FIELDS);
  const link = useFilteredLink();
  const query = useApiQuery<Schema<"OperatorTable">>(`/api/operators?${filters.queryString}`);
  return (
    <>
      <WorkFilters fields={FILTER_FIELDS} />
      <StaleBanner kinds={["telegram"]} />
      <QueryCards query={query}>
        {({ rows, total }) =>
          total === null || rows.length === 0 ? (
            <Card>
              <NoRows
                source="work"
                onClear={countActive(filters, FILTER_FIELDS) > 0 ? filters.clear : undefined}
              />
            </Card>
          ) : (
            <div className="flex flex-col gap-3 lg:gap-5">
              <WorkSummary
                work={total}
                note={t("operators.total_note", {
                  comments: total.comments,
                  time: formatWorkTime(total.response.working.average),
                })}
              />
              <Card title={t("operators.list")} note={t("operators.list_note")} flush>
                <OperatorTable rows={rows} linkTo={(id) => link(`/operatorlar/${id}`)} />
              </Card>
              {/* When nobody was the first to answer, the chart takes the whole width */}
              <div className="grid gap-3 xl:auto-cols-fr xl:grid-flow-col xl:items-start lg:gap-5">
                <AnswerSpeed response={total.response} of="everybody" />
                <WorkChart filters={filters} />
              </div>
            </div>
          )
        }
      </QueryCards>
    </>
  );
}
