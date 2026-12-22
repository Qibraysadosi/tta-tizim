import { Page } from "@/components/layout/Page";
import { Placeholder } from "@/components/layout/Placeholder";
import { t } from "@/i18n";

export default function ImportBatchPage() {
  return (
    <Page title={t("nav.import")} backTo="/import">
      <Placeholder />
    </Page>
  );
}
