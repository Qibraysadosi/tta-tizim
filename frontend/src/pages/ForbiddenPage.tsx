import { Link } from "react-router-dom";
import { Page } from "@/components/layout/Page";
import { buttonClass } from "@/components/ui/button-class";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/states";
import { useUser } from "@/hooks/useAuth";
import { t } from "@/i18n";

export default function ForbiddenPage() {
  const { role } = useUser();
  return (
    <Page title={t("forbidden.title")}>
      <Card>
        <EmptyState
          icon="lock"
          text={t("forbidden.text", { role: t(`role.${role}`) })}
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
