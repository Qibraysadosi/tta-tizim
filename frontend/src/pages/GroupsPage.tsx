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
import { EmptyState, NoRows, QueryView } from "@/components/ui/states";
import { type FiltersApi, useFilters } from "@/hooks/useFilters";
import { usePageParams } from "@/hooks/usePageParams";
import { t } from "@/i18n";
import { GroupTable } from "./groups/GroupTable";
import { endingSoonFirst } from "./groups/hours";
import { examPath, groupsPath, type List, LISTS, listParams, readList } from "./groups/lists";
import { ProblemList } from "./groups/ProblemList";

/** Groups and exams know no period, no district of a lead and no source. */
const FIELDS = ["course"] as const;

export default function GroupsPage() {
  const filters = useFilters(FIELDS);
  const [params, change] = usePageParams();
  const list = readList(params);
  const courses = filters.ids.course;

  const active = useApiQuery<Schema<"GroupPage">>(groupsPath("active", courses, params));
  const finished = useApiQuery<Schema<"GroupPage">>(groupsPath("finished", courses, params));
  const exam = useApiQuery<Schema<"StudentPage">>(examPath(courses, params, { isNumbersOnly: true }));
  const problems = exam.data?.counts;
  const counts: Record<List, number | null> = {
    active: active.data?.total ?? null,
    finished: finished.data?.total ?? null,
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
          tabs={LISTS.map((value) => ({
            value,
            label: t(`groups.list.${value}`),
            count: counts[value],
            ...(value === "not_admitted" && { mark: "danger" as const }),
            ...(value === "at_risk" && { mark: "warn" as const }),
          }))}
        />
        {list === "active" || list === "finished" ? (
          <GroupList
            list={list}
            query={list === "active" ? active : finished}
            hasOthers={(counts.active ?? 0) + (counts.finished ?? 0) > 0}
            filters={filters}
          />
        ) : (
          // A part of its own for each list: while one loads, the people of the other must not stand under its name
          <ProblemList key={list} list={list} courses={courses} />
        )}
      </Card>
    </Page>
  );
}

interface GroupListProps {
  list: "active" | "finished";
  query: UseQueryResult<Schema<"GroupPage">>;
  /** There are groups, only none in this list. */
  hasOthers: boolean;
  filters: FiltersApi;
}

function GroupList({ list, query, hasOthers, filters }: GroupListProps) {
  const [, change] = usePageParams();
  return (
    <QueryView isFlush query={query} loading={<LoadingRows rows={6} />}>
      {({ items, total, page, page_size, limits }) =>
        items.length > 0 ? (
          <>
            <GroupTable
              caption={t(`groups.list.${list}`)}
              groups={list === "active" ? endingSoonFirst(items) : items}
              limits={limits}
              isFinished={list === "finished"}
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
            {hasOthers ? (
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
