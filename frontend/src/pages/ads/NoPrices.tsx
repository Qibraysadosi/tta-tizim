import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useMeta } from "@/api/meta";
import type { Schema } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { buttonClass } from "@/components/ui/button-class";
import { Card } from "@/components/ui/Card";
import { EmptyState, NoData } from "@/components/ui/states";
import { useCan } from "@/hooks/useAuth";
import type { FiltersApi } from "@/hooks/useFilters";
import { type MessageKey, t } from "@/i18n";
import { UNKNOWN_ID } from "@/lib/filters";
import { formatPeriod } from "@/lib/format";

interface NoPricesProps {
  reason: Schema<"NoSpend">;
  filters: FiltersApi;
}

/** Why nothing can be shown, in one sentence, and the way on: the filter to remove, or the file to upload. */
export function NoPrices({ reason, filters }: NoPricesProps) {
  const { data: meta } = useMeta();
  const canImport = useCan()("import");
  const { from, to, ids, update } = filters;

  const message = (key: "source" | "unknown_course" | "course" | "period" | "leads", action: ReactNode) => (
    <Card>
      <EmptyState
        icon="ads"
        title={t(`ads.none.${key}.title`)}
        text={t(`ads.none.${key}.text`, { days: formatPeriod(from, to) })}
        action={action}
      />
    </Card>
  );
  const remove = (field: "course" | "source", label: MessageKey) => (
    <Button onClick={() => update({ ids: { ...ids, [field]: [] } })}>{t(label)}</Button>
  );

  if (meta?.freshness.some(({ kind, last_import_at }) => kind === "ads" && last_import_at === null)) {
    return (
      <Card>
        <NoData source="ads" />
      </Card>
    );
  }
  if (reason === "not_attributable") {
    return ids.course.includes(UNKNOWN_ID)
      ? message("unknown_course", remove("course", "ads.any_course"))
      : message("source", remove("source", "ads.any_source"));
  }
  const toImport = canImport && (
    <Link to="/import" className={buttonClass("secondary")}>
      {t("empty.open_import")}
    </Link>
  );
  if (reason === "leads_not_loaded") return message("leads", toImport);
  if (ids.course.length > 0) return message("course", remove("course", "ads.any_course"));
  return message("period", toImport);
}
