import { Link } from "react-router-dom";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { Icon } from "@/components/ui/icons";
import { Meter } from "@/components/ui/Meter";
import { useIsTablet } from "@/hooks/useMediaQuery";
import { t } from "@/i18n";
import { EMPTY, formatDay, formatNumber, formatPercent } from "@/lib/format";
import { describeHours, describeShortage, hoursLeft, type Limits, type Student, TONES } from "./hours";

/** Nothing can be said about a student as long as no attendance of the group was imported. */
const attended = ({ mark, attended_hours: hours }: Student) => (mark === null ? null : hours);

const shareOf = (student: Student) => {
  const hours = attended(student);
  return hours === null || student.held_hours === 0 ? null : hours / student.held_hours;
};

/**
 * Name, hours, and the hours as a bar: the thin line after it is what can still be reached, the mark is what the exam
 * asks for. All bars have one scale, so the marks stand under each other and whoever ends before them is seen at once.
 */
const columns = (limits: Limits): Column<Student>[] => [
  {
    key: "name",
    header: t("groups.column.student"),
    cell: ({ full_name: name }) => <span className="block lg:min-w-60">{name}</span>,
    sortValue: ({ full_name: name }) => name,
  },
  {
    key: "hours",
    header: t("groups.column.attended"),
    align: "end",
    cell: (student) => {
      const hours = attended(student);
      return hours === null ? EMPTY : t("groups.attended", { hours: formatNumber(hours, 1) });
    },
    sortValue: attended,
    phone: "aside",
  },
  {
    key: "scale",
    header: t("groups.column.scale", { needed: formatNumber(limits.min_attendance_hours, 1) }),
    cell: (student) =>
      student.mark && (
        <Meter
          value={student.attended_hours}
          max={limits.group_hours}
          reach={student.attended_hours + hoursLeft(student, limits)}
          needed={limits.min_attendance_hours}
          tone={TONES[student.mark]}
          className="my-1 lg:min-w-40"
        />
      ),
    phone: "full",
  },
  {
    key: "share",
    header: t("groups.column.share"),
    align: "end",
    cell: (student) => formatPercent(shareOf(student)),
    phone: "hidden",
  },
  {
    key: "reason",
    header: t("groups.column.reason"),
    // In plain ink: the bar has the colour, and in a list of problems everything would be red
    cell: (student) => {
      const reason = describeShortage(student, limits);
      return reason && <span className="text-small text-ink-2">{reason}</span>;
    },
    phone: "full",
  },
];

/** The group above its students: the way to the whole group, and how far it has got. */
function GroupHeading({ student, limits }: { student: Student; limits: Limits }) {
  const { group, course, held_hours: held, last_lesson_on: last } = student;
  const isFinished = held >= limits.group_hours;
  return (
    <Link
      to={`/guruhlar/${group.id}`}
      className="-my-2.5 flex min-h-11 items-center gap-2 py-1.5 focus-visible:-outline-offset-2 lg:-my-2 lg:min-h-10"
    >
      <span className="min-w-0 flex-1">
        <span className="font-semibold text-accent">{group.code}</span> {course?.name}
      </span>
      <span className="text-small text-ink-3">
        {isFinished && last
          ? t("groups.ended", { day: formatDay(last) })
          : `${describeHours(student, limits)} ${t("groups.hours_unit")}`}
      </span>
      <Icon name="chevron-right" className="size-4 text-ink-3" />
    </Link>
  );
}

interface StudentTableProps {
  caption: string;
  students: readonly Student[];
  limits: Limits;
  /** Students of several groups, each group under its heading; otherwise the fewest hours come first. */
  isByGroup?: boolean;
}

export function StudentTable({ caption, students, limits, isByGroup = false }: StudentTableProps) {
  const isTablet = useIsTablet();
  const all = columns(limits);
  if (isByGroup) {
    return (
      <DataTable
        caption={caption}
        // Sorting would tear the groups apart
        columns={all.filter(({ key }) => key !== "share").map((column) => ({ ...column, sortValue: undefined }))}
        rows={students}
        rowKey={({ id, group }) => `${group.id}-${id}`}
        section={{
          keyOf: ({ group }) => group.id,
          heading: (student) => <GroupHeading student={student} limits={limits} />,
        }}
      />
    );
  }
  return (
    <DataTable
      caption={caption}
      // The bar already shows the share; the reason has to be seen without scrolling sideways
      columns={isTablet ? all.filter(({ key }) => key !== "share") : all}
      rows={students}
      rowKey={({ id }) => id}
      isCompact={isTablet}
      initialSort={{ key: "hours", descending: false }}
    />
  );
}
