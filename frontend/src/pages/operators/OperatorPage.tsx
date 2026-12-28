import { Link, useLocation, useParams } from "react-router-dom";
import { useMeta } from "@/api/meta";
import { Page } from "@/components/layout/Page";
import { buttonClass } from "@/components/ui/button-class";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/states";
import { useUser } from "@/hooks/useAuth";
import { t } from "@/i18n";
import { UNKNOWN_ID } from "@/lib/filters";
import { OperatorWork } from "./OperatorWork";

/** One operator. Whose work the source does not tell is shown under the number 0, like everywhere in the filters. */
export default function OperatorPage() {
  const { id = "" } = useParams();
  const { search } = useLocation();
  const { role } = useUser();
  const { data: meta } = useMeta();
  const operatorId = /^\d{1,9}$/.test(id) ? Number(id) : null;
  const operator = meta?.operators.find((option) => option.id === operatorId);
  const list = `/operatorlar${search}`;
  // To an operator the API gives the own work, whoever is asked for: "Noma'lum operator" would stand over it
  const isMissing = operatorId === UNKNOWN_ID ? role === "operator" : meta !== undefined && !operator;

  if (operatorId === null || isMissing) {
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
