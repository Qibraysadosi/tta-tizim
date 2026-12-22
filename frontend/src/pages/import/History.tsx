import { Card } from "@/components/ui/Card";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { Pagination } from "@/components/ui/Pagination";
import { EmptyState, QueryView } from "@/components/ui/states";
import { pageNumber, usePageParams } from "@/hooks/usePageParams";
import { t } from "@/i18n";
import { EMPTY, formatDateTime, formatNumber } from "@/lib/format";
import { type Batch, useHistory } from "./api";
import { BatchBadge } from "./BatchBadge";
import { nameOfKind } from "./describe";

/** Counters mean something only when the import has been carried out. */
const figure = (batch: Batch, value: number) => (batch.status === "done" ? formatNumber(value) : EMPTY);

const COLUMNS: Column<Batch>[] = [
  {
    key: "file",
    header: t("import.column.file"),
    cell: (batch) => <span className="[overflow-wrap:anywhere]">{batch.file_name}</span>,
  },
  {
    key: "status",
    header: t("import.column.status"),
    cell: (batch) => <BatchBadge batch={batch} />,
    phone: "aside",
  },
  { key: "kind", header: t("import.column.kind"), cell: nameOfKind, phone: "line" },
  {
    key: "when",
    header: t("import.column.when"),
    cell: (batch) => <span className="whitespace-nowrap">{formatDateTime(batch.created_at)}</span>,
    phone: "line",
  },
  {
    key: "who",
    header: t("import.column.who"),
    cell: (batch) => batch.uploaded_by?.full_name ?? t("import.by_server"),
    phone: "hidden",
  },
  {
    key: "new",
    header: t("import.column.new"),
    align: "end",
    cell: (batch) => figure(batch, batch.rows_new),
    phone: "hidden",
  },
  {
    key: "updated",
    header: t("import.column.updated"),
    align: "end",
    cell: (batch) => figure(batch, batch.rows_updated),
    phone: "hidden",
  },
  {
    key: "error",
    header: t("import.column.error"),
    align: "end",
    cell: (batch) => figure(batch, batch.rows_error),
    phone: "hidden",
  },
  {
    // On a phone the counters stand in one sentence under the name of the file.
    key: "result",
    header: "",
    cell: (batch) =>
      batch.status === "done" ? (
        <span className="text-small text-ink-2">
          {[
            [t("import.column.new"), batch.rows_new] as const,
            [t("import.column.updated"), batch.rows_updated] as const,
            [t("import.column.error"), batch.rows_error] as const,
          ]
            .filter(([, value], index) => index === 0 || value > 0)
            .map(([name, value], index) => `${index === 0 ? name : name.toLowerCase()} ${formatNumber(value)}`)
            .join(", ")}
        </span>
      ) : null,
    phone: "full",
  },
];

/**
 * The wide table has columns for the counters, so it needs no sentence. The kind stands under the name of the file: in
 * a column of its own its long names would make every row three lines high.
 */
const WIDE = COLUMNS.filter(({ key }) => key !== "result" && key !== "kind").map((column) =>
  column.key === "file"
    ? {
        ...column,
        cell: (batch: Batch) => (
          <>
            {column.cell(batch)}
            <span className="block text-small font-normal text-ink-3">{nameOfKind(batch)}</span>
          </>
        ),
      }
    : column,
);

export function History({ isWide }: { isWide: boolean }) {
  const [params, change] = usePageParams();
  const query = useHistory(pageNumber(params));
  return (
    <Card title={t("import.history")} flush>
      <QueryView query={query}>
        {({ items, total, page, page_size }) =>
          total === 0 ? (
            <div className="px-4 lg:px-5">
              <EmptyState icon="import" title={t("import.history.none")} text={t("import.history.none.text")} />
            </div>
          ) : (
            <>
              <DataTable
                caption={t("import.history")}
                columns={isWide ? WIDE : COLUMNS}
                rows={items}
                rowKey={(batch) => batch.id}
                rowLink={(batch) => `/import/${batch.id}`}
              />
              <Pagination
                page={page}
                pageSize={page_size}
                total={total}
                onPageChange={(next) => change({ page: String(next) })}
              />
            </>
          )
        }
      </QueryView>
    </Card>
  );
}
