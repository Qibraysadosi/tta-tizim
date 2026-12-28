import { useState } from "react";
import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { Segmented } from "@/components/ui/Segmented";
import { QueryView } from "@/components/ui/states";
import { useFilteredLink } from "@/hooks/useFilters";
import { t } from "@/i18n";
import { UNKNOWN_ID } from "@/lib/filters";
import { EMPTY, formatNumber } from "@/lib/format";
import { type Grouping, GROUPINGS, type StageCode, wholePercent } from "./stages";

type Group = Schema<"FunnelGroup">;

/** Thirty districts would bury the few that bring most of the leads. A short rest is not worth a tap. */
const SHOWN = 8;
const SHORT_REST = 3;

const stageOf = (group: Group, code: StageCode) => group.stages.find(({ stage }) => stage === code);
const leadsOf = (group: Group) => stageOf(group, "lead")?.count ?? null;

/**
 * What operators mark themselves. Courses are compared by the marks (QARORLAR 21: the own number of a stage stands beside
 * it): in the chart whoever was found in the voucher system counts as called too, so every course would have 100%.
 */
const MARKED: readonly StageCode[] = ["processed", "keladi"];

/** Share of the leads that got to a stage. On a phone only the three that tell the story; a tap opens all six. */
function shareColumn(stage: StageCode, phone?: "hidden"): Column<Group> {
  const share = (group: Group) => {
    const { direct = null, total_share: reached = null } = stageOf(group, stage) ?? {};
    const leads = leadsOf(group);
    return MARKED.includes(stage) && direct !== null && leads ? direct / leads : reached;
  };
  return {
    key: stage,
    header: t(`funnel.column.${stage}`),
    align: "end",
    cell: (group) => wholePercent(share(group)),
    sortValue: share,
    phone,
  };
}

interface FunnelComparisonProps {
  /** Filters of the page as API parameters. */
  queryString: string;
  by: Grouping;
  onByChange: (by: Grouping) => void;
}

/** Courses, districts or sources one under another: whose leads get further. */
export function FunnelComparison({ queryString, by, onByChange }: FunnelComparisonProps) {
  return (
    <Card
      flush
      title={t("funnel.compare")}
      actions={
        <Segmented
          label={t("funnel.compare.by")}
          value={by}
          onChange={onByChange}
          options={GROUPINGS.map((value) => ({ value, label: t(`filter.${value}`) }))}
        />
      }
    >
      {/* A part of its own for every kind: while the districts load, the courses must not stand under their name */}
      <Comparison key={by} queryString={queryString} by={by} />
    </Card>
  );
}

function Comparison({ queryString, by }: Omit<FunnelComparisonProps, "onByChange">) {
  const query = useApiQuery<Schema<"Funnel">>(`/api/funnel?${queryString}&group_by=${by}`);
  const [isAllWanted, setAllWanted] = useState(false);
  const link = useFilteredLink();

  const nameOf = ({ name }: Group) => name ?? (by === "source" ? EMPTY : t(`filter.unknown.${by}`));
  const columns: Column<Group>[] = [
    { key: "name", header: t(`filter.${by}`), cell: nameOf, sortValue: nameOf },
    { key: "lead", header: t("funnel.column.lead"), align: "end", cell: (row) => formatNumber(leadsOf(row)), sortValue: leadsOf },
    shareColumn("processed", "hidden"),
    shareColumn("keladi"),
    shareColumn("voucher"),
    shareColumn("studying"),
    shareColumn("finished", "hidden"),
  ];

  return (
    <QueryView query={query} isFlush>
      {({ groups }) => {
        // Most leads first, as the API sends them
        const isComplete = isAllWanted || groups.length <= SHOWN + SHORT_REST;
        return (
          <>
            <p className="px-4 pb-1 text-small text-ink-3 lg:px-5">{t(`funnel.compare.note.${by}`)}</p>
            <DataTable
              isCompact
              caption={t("funnel.compare")}
              columns={columns}
              rows={isComplete ? groups : groups.slice(0, SHOWN)}
              rowKey={({ id }) => id ?? UNKNOWN_ID}
              // The funnel of this one alone, compared by the next thing that is worth knowing about it
              rowLink={({ id }) =>
                link("/voronka", {
                  [`${by}_id`]: String(id ?? UNKNOWN_ID),
                  group_by: by === "course" ? "district" : "course",
                })
              }
            />
            {!isComplete && (
              <div className="border-t border-rule px-2 py-1">
                <Button variant="ghost" className="w-full" onClick={() => setAllWanted(true)}>
                  {t(`funnel.compare.rest.${by}`, { count: groups.length - SHOWN })}
                </Button>
              </div>
            )}
          </>
        );
      }}
    </QueryView>
  );
}
