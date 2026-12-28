import { type QueryClient, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { api } from "@/api/client";
import { useApiQuery } from "@/api/query";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { useCan } from "@/hooks/useAuth";
import { t } from "@/i18n";
import { showToast } from "@/lib/toast";
import { RECALCULATION, type Recalculation, refusalText, SETTINGS, useChange } from "./api";

const WATCH = 3_000;

const isBusy = (state: Recalculation | undefined) => state?.status === "waiting" || state?.status === "running";

const followed = new WeakSet<QueryClient>();

/**
 * Waits for the end of a recalculation, also when the settings are left meanwhile: a page that was opened in between has
 * read the old figures and would keep them, so all pages ask again.
 */
async function follow(queryClient: QueryClient): Promise<void> {
  if (followed.has(queryClient)) return;
  followed.add(queryClient);
  try {
    let state = await api.get<Recalculation>(RECALCULATION);
    while (isBusy(state)) {
      queryClient.setQueryData([RECALCULATION], state);
      await new Promise((resolve) => setTimeout(resolve, WATCH));
      state = await api.get<Recalculation>(RECALCULATION);
    }
    queryClient.setQueryData([RECALCULATION], state);
    if (state.status !== "idle") return;
    showToast(t("settings.recalculated"));
    await queryClient.invalidateQueries();
  } catch {
    // No connection, or signed out: the next page of the settings looks again.
  } finally {
    followed.delete(queryClient);
  }
}

/** "Raqamlar qayta hisoblanmoqda" above every settings page: a change is saved at once, the figures follow a little later. */
export function RecalculationNotice() {
  const canManage = useCan()("settings:manage");
  const queryClient = useQueryClient();
  const { data } = useApiQuery<Recalculation>(RECALCULATION, { enabled: canManage, staleTime: 0 });
  const start = useChange(() => api.post<Recalculation>(`${SETTINGS}/recalculate`));

  useEffect(() => {
    if (isBusy(data)) void follow(queryClient);
  }, [data, queryClient]);

  if (!data || data.status === "idle") return null;
  if (data.status === "failed") {
    return (
      <Notice
        tone="danger"
        role="alert"
        title={t("settings.recalculation_failed")}
        action={
          <>
            <Button icon="retry" busy={start.isPending} onClick={() => start.mutate(undefined)}>
              {t("settings.recalculate")}
            </Button>
            {start.isError && <span className="self-center">{refusalText(start.error)}</span>}
          </>
        }
      >
        {t(`settings.recalculation_failed.${data.error === "interrupted" ? "interrupted" : "internal"}`)}
      </Notice>
    );
  }
  return (
    <Notice busy role="status" title={t("settings.recalculating")}>
      {t("settings.recalculating.text")}
    </Notice>
  );
}
