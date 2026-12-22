import { Link } from "react-router-dom";
import { Page } from "@/components/layout/Page";
import { buttonClass } from "@/components/ui/button-class";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/states";
import { t } from "@/i18n";

export default function NotFoundPage() {
  return (
    <Page title={t("not_found.title")}>
      <Card>
        <EmptyState
          icon="search"
          text={t("not_found.text")}
          action={
            <Link to="/" className={buttonClass("primary")}>
              {t("nav.to_home")}
            </Link>
          }
        />
      </Card>
    </Page>
  );
}
