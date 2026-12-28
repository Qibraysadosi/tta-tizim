/** Imports as the pages see them: the history, one import that may still be running, and the answers of the wizard. */
import { type Query, useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { api } from "@/api/client";
import type { ImportKind } from "@/api/meta";
import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";

export type Batch = Schema<"ImportBatchOut">;
export type BatchDetail = Schema<"ImportBatchDetail">;
export type Preview = Schema<"ImportPreview">;
export type MappingAnswer = Schema<"ImportMappingIn">;

export const IMPORTS = "/api/imports";
export const HISTORY_SIZE = 20;

/** Every kind a file can be, in the order in which the data depend on each other. */
export const IMPORT_KINDS: readonly ImportKind[] = ["telegram", "sheet", "voucher", "attendance", "ads"];

/** Files of these kinds are tables: only for them the columns can be chosen again. */
export const isTable = (kind: ImportKind | null) => kind !== null && kind !== "telegram";

export const isRunning = ({ status }: Batch) => status === "running";
export const isWaiting = ({ status }: Batch) => status === "uploaded" || status === "needs_mapping";

/** The question that the import raised while it ran, such as `looks_partial`; null for an ordinary wizard. */
export function questionOf({ status, summary }: Batch): string | null {
  return status === "needs_mapping" && typeof summary.code === "string" ? summary.code : null;
}

const WATCH_ONE = 2_000;
const WATCH_LIST = 5_000;

const watch = ({ state }: { state: { data?: Schema<"Page_ImportBatchOut_"> } }) =>
  state.data?.items.some(isRunning) ? WATCH_LIST : false;

const isHistory = ({ queryKey }: Query) => String(queryKey[0]).startsWith(`${IMPORTS}?`);

export function useHistory(page: number) {
  return useApiQuery<Schema<"Page_ImportBatchOut_">>(`${IMPORTS}?page=${page}&page_size=${HISTORY_SIZE}`, {
    staleTime: 5_000,
    refetchInterval: watch,
  });
}

/** Files that need an answer or are being read now, however many others came after them. */
export function useUnfinished() {
  const states = ["uploaded", "needs_mapping", "running"].map((status) => `status=${status}`).join("&");
  return useApiQuery<Schema<"Page_ImportBatchOut_">>(`${IMPORTS}?${states}&page_size=100`, {
    staleTime: 5_000,
    refetchInterval: watch,
  });
}

/**
 * One import, asked for again while it runs. When it has ended, everything that the panel shows is asked for anew:
 * every page depends on the imported data.
 */
export function useBatch(id: string) {
  const queryClient = useQueryClient();
  const query = useApiQuery<BatchDetail>(`${IMPORTS}/${id}`, {
    staleTime: 5_000,
    refetchInterval: ({ state }) => (state.data?.status === "running" ? WATCH_ONE : false),
  });
  const status = query.data?.status;
  const before = useRef(status);
  useEffect(() => {
    if (before.current === "running" && status !== "running") void queryClient.invalidateQueries();
    before.current = status;
  }, [status, queryClient]);
  return query;
}

/** An answer to a waiting file; the new state of the import is shown at once. */
function useBatchChange<Body>(id: number, action: "mapping" | "kind") {
  const queryClient = useQueryClient();
  const path = `${IMPORTS}/${id}`;
  return useMutation({
    mutationFn: (body: Body) => api.post<Batch>(`${path}/${action}`, body),
    onSuccess: (batch) => {
      queryClient.setQueryData<BatchDetail>([path], { ...batch, errors: [] });
      // The columns depend on the kind: the wizard must not show those of the old one.
      queryClient.removeQueries({ predicate: ({ queryKey }) => String(queryKey[0]).startsWith(`${path}/preview`) });
      void queryClient.invalidateQueries({ predicate: isHistory });
    },
    // Somebody else, or a second tap, may have answered already: then the page has to show what is really going on.
    onError: () => void queryClient.invalidateQueries({ queryKey: [path] }),
  });
}

export const useMapping = (id: number) => useBatchChange<MappingAnswer>(id, "mapping");
export const useKindChoice = (id: number) => useBatchChange<{ kind: ImportKind }>(id, "kind");
