import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { Pagination } from "@/components/ui/Pagination";
import { LoadingRows } from "@/components/ui/Skeleton";
import { EmptyState, NoData, QueryView } from "@/components/ui/states";
import { type ToggleChip, ToggleChips } from "@/components/ui/ToggleChips";
import { usePageParams } from "@/hooks/usePageParams";
import { t } from "@/i18n";
import { formatNumber } from "@/lib/format";
import { endingSoonFirst } from "./hours";
import { examPath, type ProblemListName, readMarks, type Risk, RISKS } from "./lists";
import { StudentTable } from "./StudentTable";

interface ProblemListProps {
  list: ProblemListName;
  courses: readonly number[];
}

/** Who will not take the exam, or may not: group by group, with the reason. */
export function ProblemList({ list, courses }: ProblemListProps) {
  const [params, change] = usePageParams();
  const query = useApiQuery<Schema<"StudentPage">>(examPath(courses, params));
  return (
    <QueryView isFlush query={query} loading={<LoadingRows rows={6} />}>
      {({ items, total, page, page_size, counts, limits }) =>
        counts ? (
          <>
            <Rule list={list} limits={limits} isWithOld={params.has("all_groups")} hasBars={items.length > 0} />
            <Chips list={list} counts={counts} />
            {items.length > 0 ? (
              <StudentTable
                isByGroup
                caption={t(`groups.list.${list}`)}
                students={list === "at_risk" ? endingSoonFirst(items) : items}
                limits={limits}
              />
            ) : (
              <div className="border-t border-rule px-4 lg:px-5">
                <EmptyState icon="check" title={t(`groups.none.${list}`)} />
              </div>
            )}
            <Pagination
              page={page}
              pageSize={page_size}
              total={total}
              onPageChange={(next) => change({ page: String(next) })}
            />
          </>
        ) : (
          <div className="px-4 lg:px-5">
            <NoData source="attendance" />
          </div>
        )
      }
    </QueryView>
  );
}

interface RuleProps {
  list: ProblemListName;
  limits: Schema<"ExamLimits">;
  isWithOld: boolean;
  hasBars: boolean;
}

/** What puts somebody on this list, and which groups it looks at. */
function Rule({ list, limits, isWithOld, hasBars }: RuleProps) {
  const needed = formatNumber(limits.min_attendance_hours, 1);
  return (
    <p className="px-4 pb-2.5 pt-3 text-small text-ink-2 lg:px-5">
      {t(`groups.rule.${list}`, { group: formatNumber(limits.group_hours, 1), needed })}{" "}
      {isWithOld ? t("groups.all_groups") : t("groups.recent_only", { days: limits.recent_days })}{" "}
      {/* The wide table says it in the header of the bars */}
      {hasBars && <span className="lg:hidden">{t("groups.column.scale", { needed })}.</span>}
    </p>
  );
}

type Chip = Risk | "all_groups";

/** Narrows the list to one way of being at risk, or widens it to groups whose exam is long over. */
function Chips({ list, counts }: { list: ProblemListName; counts: Schema<"ProblemCounts"> }) {
  const [params, change] = usePageParams();
  const marks = readMarks(params);
  const risks = list === "at_risk" ? RISKS : [];
  const chips: ToggleChip<Chip>[] = [
    ...risks.map((risk) => ({ value: risk, label: t(`groups.filter.${risk}`, { count: counts[risk] }) })),
    { value: "all_groups", label: t("groups.filter.all_groups") },
  ];
  // Both ways together are the whole list, so then neither is a choice
  const selected: Chip[] = risks.filter((risk) => marks.length === 1 && marks.includes(risk));
  if (params.has("all_groups")) selected.push("all_groups");

  const choose = (next: Chip[]) => {
    const wanted = RISKS.filter((risk) => next.includes(risk));
    change({
      ...(list === "at_risk" && { mark: wanted.length > 0 ? wanted : RISKS }),
      all_groups: next.includes("all_groups") ? "true" : null,
    });
  };
  return (
    <div className="pb-3">
      <ToggleChips label={t("groups.filters")} chips={chips} selected={selected} onChange={choose} />
    </div>
  );
}
