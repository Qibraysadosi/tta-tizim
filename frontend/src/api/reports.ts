/** Documents for Excel, PDF and Word: ordering one, downloading it, the list of those made so far (TZ 4.8 page 10, 4.10). */
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { t } from "@/i18n";
import type { FilterField, Filters } from "@/lib/filters";
import { isRecentApp } from "@/lib/telegram";
import { isInTelegram, postEvent } from "@/lib/telegram-bridge";
import { showToast } from "@/lib/toast";
import { api, downloadFile } from "./client";
import { errorText } from "./errors";
import { useApiQuery } from "./query";
import type { Schema } from "./types";

export type Report = Schema<"ReportOut">;
export type ReportKind = Schema<"ReportKind">;
export type ReportPage = Schema<"Page_ReportOut_">;

/** A body whose filters may be left out: the server then takes everything. */
type Order<Body, Optional extends keyof Body> = Omit<Body, Optional> & Partial<Pick<Body, Optional>>;

type FilterKeys = `${FilterField}_id`;

/** What can be ordered, one shape per kind of document. */
export type ReportOrder =
  | Schema<"DailyReportIn">
  | Order<Schema<"PeriodReportIn">, FilterKeys>
  | Order<Schema<"LeadsReportIn">, FilterKeys | "status" | "q" | "by" | "unrecognized">
  | Order<Schema<"MatchingReportIn">, FilterKeys | "subject" | "rule" | "q">
  | Order<Schema<"TabelReportIn">, "district_id">;

const REPORTS = "/api/reports";

/** The filters of a page as part of an order; `fields` as in `useFilters`, so the file has what the screen shows. */
export function filterOrder({ from, to, ids }: Filters, fields: readonly FilterField[]) {
  const chosen = (field: FilterField) => (fields.includes(field) ? [...ids[field]] : []);
  return {
    from,
    to,
    course_id: chosen("course"),
    district_id: chosen("district"),
    source_id: chosen("source"),
    operator_id: chosen("operator"),
  };
}

export function useReports(page: number, pageSize: number) {
  return useApiQuery<ReportPage>(`${REPORTS}?page=${page}&page_size=${pageSize}`);
}

type Download = Pick<Report, "id" | "file_name">;

const download = (report: Download) =>
  isInTelegram ? offerInTelegram(report) : downloadFile(`${REPORTS}/${report.id}/file`, report.file_name);

/**
 * Apps of Telegram do not save a file that a page has made itself, and its frame in Telegram Web may not either. They
 * download from an address, after a question of their own. An older app opens that address in the browser of the phone.
 */
async function offerInTelegram({ id, file_name }: Download): Promise<void> {
  const { path } = await api.post<Schema<"ReportLink">>(`${REPORTS}/${id}/link`);
  const url = new URL(path, window.location.origin).href;
  if (isRecentApp) postEvent("web_app_request_file_download", { url, file_name });
  else postEvent("web_app_open_link", { url });
}

const tellError = (error: unknown) => showToast(errorText(error), "error");

/**
 * Reads the list of documents again. To be called however an order ends: after a "timeout" the server may have made
 * the document all the same, and one that could not be deleted may be gone already.
 */
function useRefreshReports() {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries({ predicate: ({ queryKey }) => String(queryKey[0]).startsWith(REPORTS) });
}

/**
 * Makes a document and hands it to the browser to save: one tap on the screen.
 *
 *     const excel = useCreateReport();
 *     <Button busy={excel.isPending} onClick={() => excel.mutate({ kind: "matching_xlsx", ...filterOrder(filters, FIELDS) })}>
 *
 * Messages about success and failure are shown here. The document stays on the server, so when only the download has
 * failed the message says where to find it, and nobody makes it twice.
 */
export function useCreateReport() {
  const refresh = useRefreshReports();
  return useMutation({
    mutationFn: async (order: ReportOrder) => {
      const report = await api.post<Report>(REPORTS, order);
      try {
        await download(report);
        // Nobody tells whether Telegram has saved it, and an older app forgets about it when the document took long to make.
        showToast(t(isInTelegram ? "telegram.file_ready" : "reports.saved", { name: report.file_name }));
      } catch {
        showToast(t("reports.not_downloaded"), "error");
      }
      return report;
    },
    onError: tellError,
    onSettled: refresh,
  });
}

export function useDownloadReport() {
  return useMutation({ mutationFn: download, onError: tellError });
}

export function useDeleteReport() {
  const refresh = useRefreshReports();
  return useMutation({
    mutationFn: ({ id }: Pick<Report, "id">) => api.delete(`${REPORTS}/${id}`),
    onSuccess: () => showToast(t("reports.deleted")),
    onError: tellError,
    onSettled: refresh,
  });
}
