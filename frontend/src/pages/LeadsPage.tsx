import { FilterBar } from "@/components/filters/FilterBar";
import { Page } from "@/components/layout/Page";
import { Placeholder } from "@/components/layout/Placeholder";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { t } from "@/i18n";

export default function LeadsPage() {
  return (
    <Page title={t("nav.leads")}>
      <FilterBar />
      <StaleBanner kinds={["telegram"]} />
      <Placeholder />
    </Page>
  );
}
