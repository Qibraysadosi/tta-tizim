import { useState } from "react";
import { type Freshness, type ImportKind, useMeta } from "@/api/meta";
import { useToday } from "@/hooks/useToday";
import { t, tn } from "@/i18n";
import { cx } from "@/lib/cx";
import { type Day, daysBetween, toTashkent } from "@/lib/dates";
import { Icon } from "./icons";
import { ImportStrip, STRIP_LINE, StripText } from "./ImportStrip";

function describe({ kind, last_import_at, as_of }: Freshness, now: Day): string {
  const source = t(`source.${kind}`);
  if (last_import_at === null) return t("stale.never", { source });
  return tn("stale.days", daysBetween(as_of ?? toTashkent(new Date(last_import_at)).day, now), { source });
}

/**
 * Warns that the figures below are old: a manager must not judge the operators by last week's export. Always one line,
 * because the figures are what the page is for: several old sources are counted, and a tap names them.
 * `kinds` are the sources this page depends on; all of them by default.
 */
export function StaleBanner({ kinds }: { kinds?: readonly ImportKind[] }) {
  const { data } = useMeta();
  const now = useToday();
  const [isOpen, setOpen] = useState(false);
  const stale = data?.freshness.filter((item) => item.is_stale && (kinds?.includes(item.kind) ?? true)) ?? [];
  const [first, ...others] = stale;
  if (!first) return null;

  return (
    <ImportStrip>
      {others.length === 0 ? (
        <StripText>{describe(first, now)}</StripText>
      ) : (
        <button
          type="button"
          aria-expanded={isOpen}
          onClick={() => setOpen(!isOpen)}
          className={cx(STRIP_LINE, "font-medium focus-visible:-outline-offset-2")}
        >
          <Icon name="alert" className="size-4" />
          {tn("stale.several", stale.length)}
          <Icon
            name="chevron-down"
            className={cx("size-3.5 transition-transform", isOpen && "rotate-180")}
            strokeWidth={2.25}
          />
        </button>
      )}
      {isOpen && others.length > 0 && (
        <ul className="space-y-1 pb-3 pl-[2.625rem] pr-4 lg:pl-[2.875rem]">
          {stale.map((item) => (
            <li key={item.kind}>{describe(item, now)}</li>
          ))}
        </ul>
      )}
    </ImportStrip>
  );
}
