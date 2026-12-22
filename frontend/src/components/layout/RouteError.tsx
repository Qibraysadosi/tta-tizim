import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/states";
import { t } from "@/i18n";
import { FullScreen } from "./FullScreen";
import { Page } from "./Page";

/**
 * For a page that could not be shown. The usual reason is an update of the panel: the open tab asks for page code
 * that the server no longer has. Loading everything again helps then, and after a lost connection.
 * With `inShell` the menu stays, so the user can also simply go elsewhere.
 */
export function RouteError({ inShell = false }: { inShell?: boolean }) {
  const title = t("page_error.title");
  const message = (
    <EmptyState
      role="alert"
      icon="alert"
      title={inShell ? undefined : title}
      text={t("page_error.text")}
      action={
        <Button variant="primary" icon="retry" onClick={() => window.location.reload()}>
          {t("page_error.reload")}
        </Button>
      }
    />
  );
  return inShell ? (
    <Page title={title}>
      <Card>{message}</Card>
    </Page>
  ) : (
    <FullScreen>{message}</FullScreen>
  );
}
