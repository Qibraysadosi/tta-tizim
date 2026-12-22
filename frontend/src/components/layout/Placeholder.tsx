import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/states";
import { t } from "@/i18n";

/** Content of a page that is not built yet. */
export function Placeholder() {
  return (
    <Card>
      <EmptyState icon="info" title={t("placeholder.title")} text={t("placeholder.text")} />
    </Card>
  );
}
