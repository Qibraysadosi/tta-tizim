import { Page } from "@/components/layout/Page";
import { Placeholder } from "@/components/layout/Placeholder";
import { t } from "@/i18n";

export default function GroupPage() {
  return (
    <Page title={t("nav.groups")} backTo="/guruhlar">
      <Placeholder />
    </Page>
  );
}
