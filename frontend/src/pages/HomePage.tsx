import { FilterBar } from "@/components/filters/FilterBar";
import { Page } from "@/components/layout/Page";
import { Placeholder } from "@/components/layout/Placeholder";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { t } from "@/i18n";

export default function HomePage() {
  return (
    <Page title={t("nav.home")}>
      <FilterBar />
      <StaleBanner />
      <Placeholder />
    </Page>
  );
}
