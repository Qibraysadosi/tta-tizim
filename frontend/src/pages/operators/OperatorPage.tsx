import { Link, useLocation, useParams } from "react-router-dom";
import { useMeta } from "@/api/meta";
import { Page } from "@/components/layout/Page";
import { buttonClass } from "@/components/ui/button-class";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/states";
import { t } from "@/i18n";
import { UNKNOWN_ID } from "@/lib/filters";
import { OperatorWork } from "./OperatorWork";

/** One operator. Whose work the source does not tell is shown under the number 0, like everywhere in the filters. */
export default function OperatorPage() {
  const { id = "" } = useParams();
  const { search } = useLocation();
  const { data: meta } = useMeta();
  const operatorId = /^\d{1,9}$/.test(id) ? Number(id) : null;
  const operator = meta?.operators.find((option) => option.id === operatorId);
  const list = `/operatorlar${search}`;

  if (operatorId === null || (meta && !operator && operatorId !== UNKNOWN_ID)) {
    return (
      <Page title={t("operators.missing")} backTo={list}>
        <Card>
          <EmptyState
            icon="search"
            text={t("operators.missing.text")}
            action={
              <Link to={list} className={buttonClass("primary")}>
                {t("operators.to_list")}
              </Link>
            }
          />
        </Card>
      </Page>
    );
  }
  const name = operatorId === UNKNOWN_ID ? t("filter.unknown.operator") : operator?.name;
  return (
    <Page title={name ?? t("operators.name")} backTo={list}>
      <OperatorWork operatorId={operatorId} />
    </Page>
  );
}
