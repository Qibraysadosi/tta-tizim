import { marksOf, ruleLabel } from "@/components/match/explain";
import { AnswerBadge, MarkBadges } from "@/components/match/MatchBadges";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { PhoneText } from "@/components/ui/PhoneLink";
import { Typed } from "@/components/ui/Typed";
import { useIsTablet } from "@/hooks/useMediaQuery";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { EMPTY } from "@/lib/format";
import { coursesOf, type MatchRow, nameOf } from "./person";

/** The six columns the owner asked for (TZ 4.6), and nothing else. */
const COLUMNS: Column<MatchRow>[] = [
  {
    key: "name",
    header: t("vouchers.column.name"),
    cell: (row) => (row.full_name ? nameOf(row) : <Typed>{nameOf(row)}</Typed>),
  },
  {
    key: "phone",
    header: t("vouchers.column.phone"),
    // One number is enough to know somebody by; a phone shows the others when the row is opened.
    cell: ({ phones }) =>
      phones.length === 0
        ? EMPTY
        : phones.map((phone, index) => (
            <span key={index} className={cx("lg:text-small xl:text-body", index === 0 ? "block" : "hidden lg:block")}>
              <PhoneText number={phone} />
            </span>
          )),
    phone: "line",
  },
  {
    key: "course",
    header: t("vouchers.column.course"),
    cell: (row) => (row.courses.length > 0 ? coursesOf(row) : <Typed>{coursesOf(row)}</Typed>),
    phone: "line",
  },
  {
    key: "answer",
    header: t("vouchers.column.answer"),
    // On a phone the rule stands before the answer, so that the answers line up at the edge.
    cell: ({ match }) => (
      <>
        {match?.rule && (
          <span className="mr-2 text-small font-medium text-ink-3 lg:hidden">{ruleLabel(match.rule)}</span>
        )}
        <AnswerBadge match={match} />
      </>
    ),
    phone: "aside",
  },
  {
    key: "rule",
    header: t("vouchers.column.rule"),
    cell: ({ match }) =>
      match?.rule ? (
        <span className="whitespace-nowrap">
          {ruleLabel(match.rule)}{" "}
          <span className="ml-1 hidden text-small text-ink-3 xl:inline">{t(`match.by.${match.rule}`)}</span>
        </span>
      ) : null,
    phone: "hidden",
  },
  {
    key: "mark",
    header: t("vouchers.column.mark"),
    cell: ({ match }) => {
      const marks = match ? marksOf(match) : [];
      return marks.length > 0 ? <MarkBadges marks={marks} /> : null;
    },
    phone: "full",
  },
];

interface MatchTableProps {
  caption: string;
  rows: readonly MatchRow[];
  /** Address that opens the window with the details of a row. */
  linkTo: (row: MatchRow) => string;
}

export function MatchTable({ caption, rows, linkTo }: MatchTableProps) {
  return (
    <DataTable
      caption={caption}
      columns={COLUMNS}
      rows={rows}
      rowKey={({ id }) => id}
      rowLink={linkTo}
      isCompact={useIsTablet()}
      opensDialog
    />
  );
}
