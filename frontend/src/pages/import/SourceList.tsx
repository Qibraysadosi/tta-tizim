import { useState } from "react";
import { type Freshness, type ImportKind, useMeta } from "@/api/meta";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { Dialog } from "@/components/ui/Dialog";
import { Icon } from "@/components/ui/icons";
import { QueryView } from "@/components/ui/states";
import { useToday } from "@/hooks/useToday";
import { hasMessage, t, tn, type MessageKey } from "@/i18n";
import { type Day, daysBetween, toTashkent } from "@/lib/dates";
import { formatDateTime } from "@/lib/format";
import { IMPORT_KINDS } from "./api";

/** When each source was last updated; a tap tells where its file comes from. */
export function SourceList() {
  const meta = useMeta();
  const [guide, setGuide] = useState<ImportKind | null>(null);
  const now = useToday();
  return (
    <Card title={t("import.sources")} note={t("import.sources.note")} flush>
      <QueryView query={meta}>
        {({ freshness }) => (
          <ul className="border-t border-rule">
            {IMPORT_KINDS.map((kind) => {
              const source = freshness.find((item) => item.kind === kind);
              return source ? (
                <li key={kind} className="border-b border-rule last:border-b-0">
                  <SourceRow source={source} now={now} onOpen={() => setGuide(kind)} />
                </li>
              ) : null;
            })}
          </ul>
        )}
      </QueryView>
      <Dialog open={guide !== null} onClose={() => setGuide(null)} title={guide ? t(`import.guide.${guide}.title`) : ""}>
        {guide && <Guide kind={guide} />}
      </Dialog>
    </Card>
  );
}

function SourceRow({ source, now, onOpen }: { source: Freshness; now: Day; onOpen: () => void }) {
  const { kind, last_import_at: last, is_stale: isStale, limit_days: limit } = source;
  return (
    <button
      type="button"
      onClick={onOpen}
      className="flex min-h-14 w-full items-center gap-3 px-4 py-2.5 text-left hover:bg-sunken focus-visible:-outline-offset-2 active:bg-sunken lg:px-5"
    >
      <span className="min-w-0 flex-1">
        <span className="block font-medium">{t(`source.${kind}`)}</span>
        <span className="block text-small text-ink-3">
          {limit === 1 ? t("import.source.every_day") : tn("import.source.every", limit)}
        </span>
      </span>
      <span className="shrink-0 text-right">
        {last === null ? (
          <Badge tone="warn">{t("import.source.never")}</Badge>
        ) : isStale ? (
          <Badge tone="warn">
            {tn("import.source.stale", daysBetween(toTashkent(new Date(last)).day, now))}
          </Badge>
        ) : (
          <span className="text-small text-ink-2">{formatDateTime(last)}</span>
        )}
      </span>
      <Icon name="chevron-right" className="size-4 text-ink-3" />
    </button>
  );
}

/** Numbered lines exist only as far as the guide of a kind goes: "1", "2" … */
function steps(kind: ImportKind): string[] {
  const texts: string[] = [];
  for (let number = 1; ; number += 1) {
    const key = `import.guide.${kind}.${number}`;
    if (!hasMessage(key)) return texts;
    texts.push(t(key));
  }
}

function Guide({ kind }: { kind: ImportKind }) {
  const part = (name: "columns" | "note") => t(`import.guide.${kind}.${name}` as MessageKey);
  return (
    <div className="space-y-5 px-4 py-4 sm:px-5">
      <section aria-labelledby={`guide-${kind}-how`}>
        <h3 id={`guide-${kind}-how`} className="mb-2 font-semibold">
          {t("import.guide.how")}
        </h3>
        <ol className="list-decimal space-y-2 pl-5 marker:font-semibold marker:text-ink-3">
          {steps(kind).map((text) => (
            <li key={text} className="pl-1">
              {text}
            </li>
          ))}
        </ol>
      </section>
      <section aria-labelledby={`guide-${kind}-columns`}>
        <h3 id={`guide-${kind}-columns`} className="mb-1 font-semibold">
          {t("import.guide.columns")}
        </h3>
        <p className="text-ink-2">{part("columns")}</p>
      </section>
      <section aria-labelledby={`guide-${kind}-note`} className="rounded-control bg-sunken px-3.5 py-3">
        <h3 id={`guide-${kind}-note`} className="mb-1 font-semibold">
          {t("import.guide.note")}
        </h3>
        <p className="text-ink-2">{part("note")}</p>
      </section>
    </div>
  );
}
