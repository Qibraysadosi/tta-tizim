import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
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

/**
 * "Raqamlar qayta hisoblanmoqda" above every settings page: a change is saved at once, the figures follow a little later.
 * When they are there, all pages ask for them again.
 */
export function RecalculationNotice() {
  const canManage = useCan()("settings:manage");
  const queryClient = useQueryClient();
  const { data } = useApiQuery<Recalculation>(RECALCULATION, {
    enabled: canManage,
    staleTime: 0,
    refetchInterval: ({ state }) => (isBusy(state.data) ? WATCH : false),
  });
  const start = useChange(() => api.post<Recalculation>(`${SETTINGS}/recalculate`));

  const status = data?.status;
  const before = useRef(status);
  useEffect(() => {
    const wasBusy = before.current === "waiting" || before.current === "running";
    before.current = status;
    if (wasBusy && status === "idle") {
      showToast(t("settings.recalculated"));
      void queryClient.invalidateQueries();
    }
  }, [status, queryClient]);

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
