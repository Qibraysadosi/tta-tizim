import { useMeta } from "@/api/meta";
import { Page } from "@/components/layout/Page";
import { Card } from "@/components/ui/Card";
import { NoData, QueryCards } from "@/components/ui/states";
import { t } from "@/i18n";
import { NEW_KINDS } from "./reports/choices";
import { NewReport } from "./reports/NewReport";
import { ReportHistory } from "./reports/ReportHistory";

/** Reports to send on or to print: one tap for the usual ones, and those made before (TZ 4.8 page 10). */
export default function ReportsPage() {
  return (
    <Page title={t("nav.reports")}>
      <QueryCards query={useMeta()}>
        {({ first_day, last_day }) =>
          first_day && last_day ? (
            // Its upper line lies under the one of the title bar
            <Card flush className="-mt-px lg:mt-0">
              <ul className="-mt-2 divide-y divide-rule">
                {NEW_KINDS.map((kind) => (
                  <NewReport key={kind} kind={kind} firstDay={first_day} lastDay={last_day} />
                ))}
              </ul>
            </Card>
          ) : (
            <Card>
              <NoData source="telegram" />
            </Card>
          )
        }
      </QueryCards>
      <ReportHistory />
    </Page>
  );
}
