import { Page } from "@/components/layout/Page";
import { Placeholder } from "@/components/layout/Placeholder";
import { t } from "@/i18n";

export default function LeadPage() {
  return (
    <Page title={t("nav.leads")} backTo="/lidlar">
      <Placeholder />
    </Page>
  );
}
