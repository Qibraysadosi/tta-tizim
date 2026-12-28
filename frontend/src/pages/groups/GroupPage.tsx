import { Link, useParams } from "react-router-dom";
import { ApiError } from "@/api/errors";
import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { Page } from "@/components/layout/Page";
import { buttonClass } from "@/components/ui/button-class";
import { Card } from "@/components/ui/Card";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { StatTile, TileGrid } from "@/components/ui/StatTile";
import { EmptyState, QueryCards } from "@/components/ui/states";
import { useIsWide } from "@/hooks/useMediaQuery";
import { t } from "@/i18n";
import { EMPTY, formatDay, formatNumber, formatPercent } from "@/lib/format";
import { describeEnd, type Group, type Limits } from "./hours";
import { StudentTable } from "./StudentTable";

type GroupDetail = Schema<"GroupDetail">;

/** One group: how far it has got, and every student with the hours. */
export default function GroupPage() {
  const { id = "" } = useParams();
  const isNumber = /^[1-9]\d{0,8}$/.test(id);
  const query = useApiQuery<GroupDetail>(`/api/groups/${id}`, { enabled: isNumber });
  const isMissing = !isNumber || (query.error instanceof ApiError && query.error.status === 404);

  return (
    <Page title={isMissing ? t("groups.missing") : titleOf(query.data)} backTo="/guruhlar">
      {isMissing ? (
        <Card>
          <EmptyState
            icon="search"
            text={t("groups.missing.text")}
            action={
              <Link to="/guruhlar" className={buttonClass("primary")}>
                {t("groups.to_list")}
              </Link>
            }
          />
        </Card>
      ) : (
        <QueryCards query={query}>{(detail) => <Content detail={detail} />}</QueryCards>
      )}
    </Page>
  );
}

const titleOf = (detail: GroupDetail | undefined) =>
  detail ? [detail.group.code, detail.group.course?.name].filter(Boolean).join(" ") : t("groups.group");

function Content({ detail: { group, students, limits } }: { detail: GroupDetail }) {
  const hasAttendance = group.average_attendance !== null;
  const isWide = useIsWide();
  // The wide table says it in the header of the bars
  const scaleNote = !isWide && t("groups.scale_note", { needed: formatNumber(limits.min_attendance_hours, 1) });
  return (
    <div className="flex flex-col gap-3 max-lg:-mt-px lg:gap-5">
      <GroupTiles group={group} limits={limits} />
      <StaleBanner kinds={["attendance"]} />
      <Card
        flush
        title={t("groups.column.students")}
        note={hasAttendance ? scaleNote : t("groups.no_attendance.text")}
      >
        {students.length > 0 ? (
          <StudentTable caption={t("groups.column.students")} students={students} limits={limits} />
        ) : (
          <p className="px-4 pb-4 pt-1 text-ink-2 lg:px-5">{t("groups.no_students")}</p>
        )}
      </Card>
    </div>
  );
}

/** How many of those at risk are beyond help; nothing when all of them can still make it. */
function describeRisk({ impossible, pace }: Schema<"ProblemCounts">): string | null {
  if (impossible + pace === 0) return t("groups.nobody_at_risk");
  if (impossible === 0) return null;
  return pace === 0 ? t("groups.all_impossible") : t("groups.impossible", { count: impossible });
}

function GroupTiles({ group, limits }: { group: Group; limits: Limits }) {
  const { problems, average_attendance: average, is_finished: isFinished } = group;
  const atRisk = problems ? problems.impossible + problems.pace : null;
  return (
    <TileGrid>
      <StatTile
        label={t("groups.column.hours")}
        value={formatNumber(group.held_hours, 1)}
        unit={
          group.held_hours === null ? undefined : t("groups.of_total", { total: formatNumber(limits.group_hours, 1) })
        }
        note={describeEnd(group)}
      />
      <StatTile
        label={t("groups.column.attendance")}
        value={formatPercent(average)}
        note={average === null ? t("groups.no_attendance") : t("groups.students", { count: group.students })}
      />
      {isFinished ? (
        <StatTile
          label={t("groups.list.not_admitted")}
          value={formatNumber(problems?.not_admitted)}
          tone={problems?.not_admitted ? "attention" : undefined}
          note={problems?.not_admitted === 0 && t("groups.everybody_admitted")}
        />
      ) : (
        <StatTile
          label={t("groups.list.at_risk")}
          value={formatNumber(atRisk)}
          // Red only when some of them are beyond help
          tone={problems?.impossible ? "attention" : atRisk ? "warning" : undefined}
          note={problems && describeRisk(problems)}
        />
      )}
      <StatTile
        label={t("groups.last_lesson")}
        value={group.last_lesson_on ? formatDay(group.last_lesson_on) : EMPTY}
        note={group.starts_on && t("groups.started", { day: formatDay(group.starts_on) })}
      />
    </TileGrid>
  );
}
