import { Badge } from "@/components/ui/Badge";
import { t } from "@/i18n";
import { type Batch, isWaiting } from "./api";

/** How far an import has got. */
export function BatchBadge({ batch }: { batch: Batch }) {
  if (isWaiting(batch)) return <Badge tone="warn">{t("import.status.answer")}</Badge>;
  if (batch.status === "running") return <Badge tone="accent">{t("import.status.running")}</Badge>;
  if (batch.status === "failed") return <Badge tone="danger">{t("import.status.failed")}</Badge>;
  return <Badge tone="success">{t("import.status.done")}</Badge>;
}
