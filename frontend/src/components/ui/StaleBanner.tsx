import { Link } from "react-router-dom";
import { type Freshness, type ImportKind, useMeta } from "@/api/meta";
import { useCan } from "@/hooks/useAuth";
import { t, tn } from "@/i18n";
import { daysBetween, today, toTashkent } from "@/lib/dates";
import { Icon } from "./icons";

function describe({ kind, last_import_at }: Freshness): string {
  const source = t(`source.${kind}`);
  if (last_import_at === null) return t("stale.never", { source });
  const days = daysBetween(toTashkent(new Date(last_import_at)).day, today());
  return tn("stale.days", days, { source });
}

/**
 * Warns that the figures below are old: a manager must not judge the operators by last week's export.
 * `kinds` are the sources this page depends on; all of them by default.
 */
export function StaleBanner({ kinds }: { kinds?: readonly ImportKind[] }) {
  const { data } = useMeta();
  const canImport = useCan()("import");
  const stale = data?.freshness.filter((item) => item.is_stale && (kinds?.includes(item.kind) ?? true)) ?? [];
  if (stale.length === 0) return null;

  return (
    <div className="flex gap-2.5 border-y border-rule bg-warn-soft px-4 py-2.5 text-small text-warn lg:rounded-sheet lg:border lg:px-5">
      <Icon name="alert" className="mt-px size-4" />
      <ul className="min-w-0 flex-1 space-y-0.5">
        {stale.map((item) => (
          <li key={item.kind}>{describe(item)}</li>
        ))}
      </ul>
      {canImport && (
        <Link to="/import" className="-my-2.5 flex min-h-11 items-center self-center font-semibold underline underline-offset-2">
          {t("nav.import")}
        </Link>
      )}
    </div>
  );
}
