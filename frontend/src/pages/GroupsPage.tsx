import type { UseQueryResult } from "@tanstack/react-query";
import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { FilterBar } from "@/components/filters/FilterBar";
import { Page } from "@/components/layout/Page";
import { Card } from "@/components/ui/Card";
import { CounterTabs } from "@/components/ui/CounterTabs";
import { Pagination } from "@/components/ui/Pagination";
import { LoadingRows } from "@/components/ui/Skeleton";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { EmptyState, NoData, NoRows, QueryView } from "@/components/ui/states";
import { type FiltersApi, useFilters } from "@/hooks/useFilters";
import { usePageParams } from "@/hooks/usePageParams";
import { t } from "@/i18n";
import { GroupTable } from "./groups/GroupTable";
import { examPath, groupsPath, isOfGroups, type List, LISTS, listParams, type Progress, readList } from "./groups/lists";
import { ProblemList } from "./groups/ProblemList";

/** Groups and exams know no period, no district of a lead and no source. */
const FIELDS = ["course"] as const;

export default function GroupsPage() {
  const filters = useFilters(FIELDS);
  const [params, change] = usePageParams();
  const list = readList(params);
  const courses = filters.ids.course;

  const groups = useApiQuery<Schema<"GroupPage">>(groupsPath(courses, params));
  const exam = useApiQuery<Schema<"StudentPage">>(examPath(courses, params, { isNumbersOnly: true }));
  const progress = groups.data?.counts;
  const problems = exam.data?.counts;
  // Only the voucher list is there: which groups are running, nobody can tell
  const isNothingKnown = progress !== undefined && isWithoutAttendance(progress);
  const counts: Record<List, number | null> = {
    active: isNothingKnown ? null : (progress?.active ?? null),
    finished: isNothingKnown ? null : (progress?.finished ?? null),
    unknown: progress?.unknown ?? null,
    not_admitted: problems?.not_admitted ?? null,
    at_risk: problems ? problems.impossible + problems.pace : null,
  };

  return (
    <Page title={t("nav.groups")}>
      <FilterBar fields={FIELDS} hasPeriod={false} />
      <StaleBanner kinds={["attendance"]} />
      <Card flush>
        <CounterTabs
          label={t("groups.lists")}
          value={list}
          onChange={(next) => change(listParams(next))}
          // Usually every group has attendance, and then nobody asks for those without it
          tabs={LISTS.filter((value) => value !== "unknown" || counts.unknown || list === value).map((value) => ({
            value,
            label: t(`groups.list.${value}`),
            count: counts[value],
            ...(value === "not_admitted" && { mark: "danger" as const }),
            ...(value === "at_risk" && { mark: "warn" as const }),
          }))}
        />
        {isOfGroups(list) ? (
          <GroupList list={list} query={groups} filters={filters} />
        ) : (
          // A part of its own for each list: while one loads, the people of the other must not stand under its name
          <ProblemList key={list} list={list} courses={courses} />
        )}
      </Card>
    </Page>
  );
}

const isWithoutAttendance = ({ active, finished, unknown }: Schema<"GroupCounts">) =>
  active + finished === 0 && unknown > 0;

interface GroupListProps {
  list: Progress;
  query: UseQueryResult<Schema<"GroupPage">>;
  filters: FiltersApi;
}

function GroupList({ list, query, filters }: GroupListProps) {
  const [, change] = usePageParams();
  return (
    <QueryView isFlush query={query} loading={<LoadingRows rows={6} />}>
      {({ items, total, page, page_size, counts, limits }) =>
        items.length > 0 ? (
          <>
            <GroupTable
              caption={t(`groups.list.${list}`)}
              groups={items}
              limits={limits}
              list={list}
            />
            <Pagination
              page={page}
              pageSize={page_size}
              total={total}
              onPageChange={(next) => change({ page: String(next) })}
            />
          </>
        ) : (
          <div className="px-4 lg:px-5">
            {isWithoutAttendance(counts) ? (
              <NoData source="attendance" />
            ) : counts.active + counts.finished + counts.unknown > 0 ? (
              <EmptyState icon="groups" title={t(`groups.none.${list}`)} />
            ) : (
              <NoRows source="attendance" onClear={filters.ids.course.length > 0 ? filters.clear : undefined} />
            )}
          </div>
        )
      }
    </QueryView>
  );
}
