import { Page } from "@/components/layout/Page";
import { Placeholder } from "@/components/layout/Placeholder";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { t } from "@/i18n";

export default function TabelPage() {
  return (
    <Page title={t("nav.tabel")}>
      <StaleBanner kinds={["attendance"]} />
      <Placeholder />
    </Page>
  );
}
