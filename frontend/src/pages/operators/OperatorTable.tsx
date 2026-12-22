import type { Schema } from "@/api/types";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { StatusStrip } from "@/components/ui/StatusStrip";
import { useIsWide } from "@/hooks/useMediaQuery";
import { t } from "@/i18n";
import { UNKNOWN_ID } from "@/lib/filters";
import { formatNumber, formatWorkTime } from "@/lib/format";

type Row = Schema<"OperatorRow">;

const nameOf = ({ operator }: Row) => operator?.name ?? t("filter.unknown.operator");
const answerOf = ({ work }: Row) => work.response.working.average;

const columns = (largest: number): Column<Row>[] => [
  { key: "name", header: t("operators.name"), cell: nameOf, sortValue: nameOf },
  {
    key: "handled",
    header: t("operators.handled"),
    align: "end",
    cell: ({ work }) => <span className="font-semibold">{formatNumber(work.handled)}</span>,
    sortValue: ({ work }) => work.handled,
    phone: "aside",
  },
  {
    key: "result",
    header: t("operators.result"),
    cell: ({ work }) => <StatusStrip counts={work.statuses} outOf={largest} className="lg:w-24 xl:w-80" />,
    phone: "full",
  },
  {
    key: "keladi",
    header: t("operators.keladi"),
    align: "end",
    cell: ({ work }) => <Labelled name={t("operators.keladi")}>{formatNumber(work.statuses.keladi)}</Labelled>,
    sortValue: ({ work }) => work.statuses.keladi,
    phone: "line",
  },
  {
    key: "comments",
    header: t("operators.comments"),
    align: "end",
    cell: ({ work }) => formatNumber(work.comments),
    sortValue: ({ work }) => work.comments,
    phone: "hidden",
  },
  {
    key: "answer",
    header: t("operators.answer"),
    align: "end",
    cell: (row) => <Labelled name={t("operators.answer")}>{formatWorkTime(answerOf(row))}</Labelled>,
    sortValue: answerOf,
    phone: "line",
  },
];

/** On a phone both figures stand in one line, so each brings its name; in the table the header says it. */
const Labelled = ({ name, children }: { name: string; children: string }) => (
  <>
    <span className="text-ink-3 lg:hidden">{name} </span>
    <span className="text-ink">{children}</span>
  </>
);

interface OperatorTableProps {
  rows: readonly Row[];
  linkTo: (operatorId: number) => string;
}

/** Everybody who did something. A strip is as long as the work was much: who did more is seen before it is read. */
export function OperatorTable({ rows, linkTo }: OperatorTableProps) {
  const isWide = useIsWide();
  return (
    <DataTable
      caption={t("operators.list")}
      columns={columns(Math.max(...rows.map(({ work }) => work.handled)))}
      rows={rows}
      rowKey={({ operator }) => operator?.id ?? UNKNOWN_ID}
      rowLink={({ operator }) => linkTo(operator?.id ?? UNKNOWN_ID)}
      initialSort={{ key: "handled", descending: true }}
      isCompact={isWide}
    />
  );
}
