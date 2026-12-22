import { FilterBar } from "@/components/filters/FilterBar";
import { Page } from "@/components/layout/Page";
import { Placeholder } from "@/components/layout/Placeholder";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { t } from "@/i18n";

export default function VouchersPage() {
  return (
    <Page title={t("nav.vouchers")}>
      <FilterBar fields={["course", "district", "source"]} />
      <StaleBanner kinds={["telegram", "sheet", "voucher"]} />
      <Placeholder />
    </Page>
  );
}
