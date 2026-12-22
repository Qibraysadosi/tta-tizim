import { FilterBar } from "@/components/filters/FilterBar";
import { Page } from "@/components/layout/Page";
import { Placeholder } from "@/components/layout/Placeholder";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { t } from "@/i18n";

export default function OperatorsPage() {
  return (
    <Page title={t("nav.operators")}>
      <FilterBar fields={["course", "source", "operator"]} />
      <StaleBanner kinds={["telegram"]} />
      <Placeholder />
    </Page>
  );
}
