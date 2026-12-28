import { Badge } from "@/components/ui/Badge";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { Meter } from "@/components/ui/Meter";
import { t } from "@/i18n";
import { EMPTY, formatNumber, formatPercent } from "@/lib/format";
import { describeEnd, describeHours, type Group, type Limits } from "./hours";
import type { Progress } from "./lists";

/** How many students of the group have a problem with the exam. */
function ProblemBadge({ problems }: Pick<Group, "problems">) {
  if (!problems) return null;
  const { not_admitted: notAdmitted, impossible, pace } = problems;
  if (notAdmitted > 0) return <Badge tone="danger">{t("groups.not_admitted", { count: notAdmitted })}</Badge>;
  if (impossible + pace === 0) return null;
  // As on the page of the group: red when some of them are beyond help
  return <Badge tone={impossible > 0 ? "danger" : "warn"}>{t("groups.at_risk", { count: impossible + pace })}</Badge>;
}

const hoursColumn = (limits: Limits): Column<Group> => ({
  key: "hours",
  header: t("groups.column.hours"),
  cell: (group) => (
    <span className="flex items-center gap-3">
      <span className="min-w-0 flex-1 lg:hidden xl:block xl:min-w-32">
        <Meter value={group.held_hours ?? 0} max={limits.group_hours} />
      </span>
      {/* As wide as "120 / 120", so that all bars have one length */}
      <span className="min-w-[5.75rem] whitespace-nowrap text-right text-small lg:min-w-[4.75rem] lg:text-body">
        {describeHours(group, limits)} <span className="lg:hidden">{t("groups.hours_unit")}</span>
      </span>
    </span>
  ),
  phone: "full",
});

const allColumns = (limits: Limits): Column<Group>[] => [
  {
    key: "code",
    header: t("groups.column.code"),
    cell: ({ code, course }) => (
      <>
        {code} <span className="font-normal">{course?.name ?? t("groups.unknown_course")}</span>
      </>
    ),
  },
  {
    key: "exam",
    header: t("groups.column.exam"),
    cell: ({ problems }) => <ProblemBadge problems={problems} />,
    phone: "aside",
  },
  hoursColumn(limits),
  {
    key: "end",
    header: t("groups.column.end"),
    cell: (group) => <span className="lg:whitespace-nowrap">{describeEnd(group) ?? EMPTY}</span>,
    phone: "corner",
  },
  {
    key: "students",
    header: t("groups.column.students"),
    align: "end",
    cell: ({ students }) => (
      <>
        <span className="lg:hidden">{t("groups.students", { count: students })}</span>
        <span className="hidden lg:inline">{formatNumber(students)}</span>
      </>
    ),
    phone: "line",
  },
  {
    key: "attendance",
    header: t("groups.column.attendance_short"),
    align: "end",
    cell: ({ average_attendance: average }) => (
      <>
        <span className="lg:hidden">
          {average === null ? t("groups.no_attendance") : t("groups.attendance", { percent: formatPercent(average) })}
        </span>
        <span className="hidden lg:inline">{formatPercent(average)}</span>
      </>
    ),
    phone: "line",
  },
];

/** What a list has to say nothing about: all hours of a finished group are over, and without attendance they are unknown. */
const LEFT_OUT: Record<Progress, readonly string[]> = {
  active: [],
  finished: ["hours"],
  unknown: ["hours", "exam", "attendance"],
};

interface GroupTableProps {
  caption: string;
  groups: readonly Group[];
  limits: Limits;
  list: Progress;
}

export function GroupTable({ caption, groups, limits, list }: GroupTableProps) {
  return (
    <DataTable
      caption={caption}
      columns={allColumns(limits).filter(({ key }) => !LEFT_OUT[list].includes(key))}
      rows={groups}
      rowKey={({ id }) => id}
      rowLink={({ id }) => `/guruhlar/${id}`}
    />
  );
}
