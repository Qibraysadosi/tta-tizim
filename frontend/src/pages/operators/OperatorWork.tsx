import { Link } from "react-router-dom";
import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/icons";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { NoRows, QueryCards, QueryView } from "@/components/ui/states";
import { useFilteredLink, useFilters } from "@/hooks/useFilters";
import { t } from "@/i18n";
import { countActive, FILTER_FIELDS, type Filters, toQueryString } from "@/lib/filters";
import { LeadTable } from "../leads/LeadTable";
import { AnswerSpeed } from "./AnswerSpeed";
import { WorkChart } from "./WorkChart";
import { WorkFilters } from "./WorkFilters";
import { WorkSummary } from "./WorkSummary";

/** The operator is given, so there is nothing to choose. */
const FIELDS = ["course", "district", "source"] as const;

/** So many leads show what the work was like; the whole list has a page of its own. */
const SHOWN = 10;

/** Work of one operator with the leads behind it. `operatorId` is null for an account without an operator. */
export function OperatorWork({ operatorId }: { operatorId: number | null }) {
  const chosen = useFilters(FIELDS);
  const filters: Filters = { ...chosen, ids: { ...chosen.ids, operator: operatorId === null ? [] : [operatorId] } };
  const query = useApiQuery<Schema<"OperatorTable">>(`/api/operators?${toQueryString(filters, FILTER_FIELDS)}`);
  return (
    <>
      <WorkFilters fields={FIELDS} />
      <StaleBanner kinds={["telegram"]} />
      <QueryCards query={query}>
        {({ total }) =>
          total === null || total.handled === 0 ? (
            <Card>
              <NoRows source="work" onClear={countActive(chosen, FIELDS) > 0 ? chosen.clear : undefined} />
            </Card>
          ) : (
            <div className="flex flex-col gap-3 lg:gap-5">
              <WorkSummary work={total} note={t("operators.comments_written", { count: total.comments })} />
              {/* Side by side only from 1280 px on: next to the menu, a smaller screen has no room for two tables */}
              <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-3 lg:gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
                <WorkedLeads filters={filters} operatorId={operatorId} />
                <div className="flex flex-col gap-3 lg:gap-5">
                  <AnswerSpeed response={total.response} of="operator" />
                  <WorkChart filters={filters} />
                </div>
              </div>
            </div>
          )
        }
      </QueryCards>
    </>
  );
}

/** The newest of the leads this operator has worked on; the link leads to exactly as many as the summary counts. */
function WorkedLeads({ filters, operatorId }: { filters: Filters; operatorId: number | null }) {
  const link = useFilteredLink();
  const asked = `${toQueryString(filters, FILTER_FIELDS)}&by=work&page_size=${SHOWN}`;
  const query = useApiQuery<Schema<"LeadPage">>(`/api/leads?${asked}`);
  const own: Record<string, string> = operatorId === null ? {} : { operator_id: String(operatorId) };
  return (
    <Card title={t("operators.leads")} flush>
      <QueryView isFlush query={query}>
        {({ items, total }) => (
          <>
            <LeadTable
              caption={t("operators.leads")}
              leads={items}
              linkTo={({ id }) => link(`/lidlar/${id}`, { ...own, by: "work" })}
              isShort
            />
            {total > items.length && (
              <Link
                to={link("/lidlar", { ...own, by: "work" })}
                className="flex min-h-12 items-center gap-1 border-t border-rule px-4 font-semibold text-accent hover:bg-sunken focus-visible:-outline-offset-2 active:bg-sunken lg:px-5"
              >
                <span className="flex-1">{t("operators.all_leads", { count: total })}</span>
                <Icon name="chevron-right" className="size-4" />
              </Link>
            )}
          </>
        )}
      </QueryView>
    </Card>
  );
}
