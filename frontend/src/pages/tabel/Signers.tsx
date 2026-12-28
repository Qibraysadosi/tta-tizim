import { Link } from "react-router-dom";
import type { Schema } from "@/api/types";
import { Icon } from "@/components/ui/icons";
import { useCan } from "@/hooks/useAuth";
import { t } from "@/i18n";

/** Whose names stand on the document. A missing one is worth knowing before thirty sheets have been printed. */
export function Signers({ signers }: { signers: Schema<"Signers"> }) {
  const canEdit = useCan()("settings:manage");
  const people = [
    { title: signers.director_title, name: signers.director_name },
    { title: signers.responsible_title, name: signers.responsible_name },
  ];
  return (
    <dl aria-label={t("tabel.signers")} className="grid gap-y-1.5 lg:grid-flow-col lg:gap-x-10">
      {people.map(({ title, name }) => (
        <div key={title} className="flex flex-wrap items-baseline gap-x-2">
          <dt className="text-ink-3">{title}</dt>
          {name ? (
            <dd className="font-medium">{name}</dd>
          ) : (
            <dd className="flex flex-wrap items-baseline gap-x-1.5 font-medium text-warn">
              <Icon name="alert" className="size-4 self-center" />
              {t("tabel.no_signer")}
              {canEdit && (
                <Link to="/sozlamalar/tabel" className="-my-3 inline-flex min-h-11 items-center font-semibold underline underline-offset-2">
                  {t("tabel.open_settings")}
                </Link>
              )}
            </dd>
          )}
        </div>
      ))}
    </dl>
  );
}
