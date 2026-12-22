import { Page } from "@/components/layout/Page";
import { Placeholder } from "@/components/layout/Placeholder";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { t } from "@/i18n";

export default function GroupsPage() {
  return (
    <Page title={t("nav.groups")}>
      <StaleBanner kinds={["attendance"]} />
      <Placeholder />
    </Page>
  );
}
