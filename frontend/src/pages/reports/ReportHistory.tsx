import { useState } from "react";
import { useMeta } from "@/api/meta";
import { type Report, useDeleteReport, useDownloadReport, useReports } from "@/api/reports";
import { Card } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { IconButton } from "@/components/ui/IconButton";
import { Pagination } from "@/components/ui/Pagination";
import { LoadingRows } from "@/components/ui/Skeleton";
import { QueryView } from "@/components/ui/states";
import { useCan } from "@/hooks/useAuth";
import { pageNumber, usePageParams } from "@/hooks/usePageParams";
import { useToday } from "@/hooks/useToday";
import { t } from "@/i18n";
import { formatDateTime, formatFileSize } from "@/lib/format";
import { describeReport } from "./describe";

const PAGE_SIZE = 10;

/** Documents made so far, on this and on other pages: to get one again, and for an administrator to remove it. */
export function ReportHistory() {
  const now = useToday();
  const { data: meta } = useMeta();
  const canDelete = useCan()("settings:manage");
  const [params, change] = usePageParams();
  const page = pageNumber(params);
  const query = useReports(page, PAGE_SIZE);
  const [doomed, setDoomed] = useState<Report | null>(null);

  const columns: Column<Report>[] = [
    {
      key: "name",
      header: t("reports.name"),
      cell: (report) => (
        <>
          {t(`reports.kind.${report.kind}`)}
          <span className="block text-small font-normal text-ink-2">{describeReport(report, meta, now)}</span>
        </>
      ),
    },
    {
      key: "created",
      header: t("reports.created"),
      cell: ({ created_at }) => formatDateTime(created_at),
      phone: "line",
    },
    {
      key: "author",
      header: t("reports.author"),
      cell: ({ created_by }) => created_by?.full_name ?? null,
      phone: "line",
    },
    {
      key: "size",
      header: t("reports.size"),
      align: "end",
      cell: ({ file_size }) => (
        <span className="text-small font-normal text-ink-3 lg:text-body lg:text-ink">{formatFileSize(file_size)}</span>
      ),
      phone: "aside",
    },
    {
      key: "actions",
      header: t("reports.actions"),
      align: "end",
      cell: (report) => <Actions report={report} onDelete={canDelete ? () => setDoomed(report) : undefined} />,
      phone: "actions",
    },
  ];

  return (
    <Card title={t("reports.history")} flush>
      <QueryView query={query} loading={<LoadingRows rows={3} />}>
        {({ items, total }) =>
          total === 0 ? (
            <p className="px-4 pb-5 pt-1 text-ink-3 lg:px-5">{t("reports.history_empty")}</p>
          ) : (
            <>
              <DataTable caption={t("reports.history")} columns={columns} rows={items} rowKey={({ id }) => id} />
              <Pagination
                page={page}
                pageSize={PAGE_SIZE}
                total={total}
                onPageChange={(next) => change({ page: String(next) })}
              />
            </>
          )
        }
      </QueryView>
      <DeleteReport
        report={doomed}
        onClose={() => setDoomed(null)}
        onDeleted={() => {
          setDoomed(null);
          // The last one of its page: that page is gone too
          if (page > 1 && query.data?.items.length === 1) change({ page: String(page - 1) });
        }}
      />
    </Card>
  );
}

function Actions({ report, onDelete }: { report: Report; onDelete?: () => void }) {
  const download = useDownloadReport();
  const name = report.file_name;
  return (
    <div className="flex justify-end lg:-my-2 lg:-mr-2.5">
      <IconButton
        icon="download"
        label={t("reports.download", { name })}
        // Not `disabled`: the keyboard would lose its place while the file is on its way
        aria-busy={download.isPending || undefined}
        className={download.isPending ? "opacity-45" : undefined}
        onClick={() => {
          if (!download.isPending) download.mutate(report);
        }}
      />
      {onDelete && <IconButton icon="trash" label={t("reports.delete", { name })} onClick={onDelete} />}
    </div>
  );
}

interface DeleteReportProps {
  /** null: nothing is asked. */
  report: Report | null;
  onClose: () => void;
  onDeleted: () => void;
}

function DeleteReport({ report, onClose, onDeleted }: DeleteReportProps) {
  const removal = useDeleteReport();
  return (
    <ConfirmDialog
      open={report !== null}
      onClose={onClose}
      title={t("reports.delete_title")}
      confirm={t("action.delete")}
      busy={removal.isPending}
      onConfirm={() => report && removal.mutate(report, { onSuccess: onDeleted, onError: onClose })}
    >
      {t("reports.delete_text", { name: report?.file_name ?? "" })}
    </ConfirmDialog>
  );
}
