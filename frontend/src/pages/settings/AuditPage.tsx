import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { Card } from "@/components/ui/Card";
import { Select } from "@/components/ui/fields";
import { Icon } from "@/components/ui/icons";
import { Pagination } from "@/components/ui/Pagination";
import { EmptyState, QueryView } from "@/components/ui/states";
import { pageNumber, usePageParams } from "@/hooks/usePageParams";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { formatDateTime } from "@/lib/format";
import { type Account, USERS } from "./api";
import { type AuditEntry, describeAudit } from "./audit";
import { SettingsFrame } from "./SettingsFrame";

const PAGE_SIZE = 50;

/** "Bugun 12:20" begins with a capital letter, as a label of its own does. */
const insideSentence = (moment: string) => moment.charAt(0).toLowerCase() + moment.slice(1);

/** Who did what in the panel and when (TZ 4.10, 4.12). */
export default function AuditPage() {
  const [params, change] = usePageParams();
  const user = /^\d+$/.test(params.get("kim") ?? "") ? params.get("kim") : null;
  const accounts = useApiQuery<Account[]>(USERS);
  const query = useApiQuery<Schema<"Page_AuditEntry_">>(
    `/api/audit?page=${pageNumber(params)}&page_size=${PAGE_SIZE}${user ? `&user_id=${user}` : ""}`,
    { staleTime: 0 },
  );
  return (
    <SettingsFrame title={t("settings.page.audit")} intro={t("settings.audit.intro")}>
      <Card flush>
        <div className="px-4 pb-3 pt-3 lg:max-w-sm lg:px-5">
          <Select
            label={t("settings.audit.who")}
            value={user ?? ""}
            onChange={(event) => change({ kim: event.target.value || null })}
            options={[
              { value: "", label: t("settings.audit.everybody") },
              ...(accounts.data ?? []).map(({ id, full_name: name }) => ({ value: String(id), label: name })),
            ]}
          />
        </div>
        <QueryView query={query}>
          {({ items, total, page, page_size: size }) =>
            items.length > 0 ? (
              <>
                <ul className="border-t border-rule">
                  {inRuns(items).map((run) => (
                    <li key={run.latest.id} className="border-b border-rule px-4 py-3 last:border-b-0 lg:px-5">
                      <Entry run={run} />
                    </li>
                  ))}
                </ul>
                <Pagination page={page} pageSize={size} total={total} onPageChange={(next) => change({ page: String(next) })} />
              </>
            ) : (
              <div className="border-t border-rule px-4 lg:px-5">
                <EmptyState icon="search" title={t("settings.audit.none")} text={t("settings.audit.none.text")} />
              </div>
            )
          }
        </QueryView>
      </Card>
    </SettingsFrame>
  );
}

interface Run {
  latest: AuditEntry;
  earliest: AuditEntry;
  count: number;
}

/** The same thing done by the same person several times in a row becomes one line: ten sign-ins would hide the rest. */
function inRuns(entries: readonly AuditEntry[]): Run[] {
  const runs: Run[] = [];
  for (const entry of entries) {
    const run = runs.at(-1);
    const isSame =
      run?.latest.user_id === entry.user_id &&
      run.latest.ip === entry.ip &&
      JSON.stringify(describeAudit(run.latest)) === JSON.stringify(describeAudit(entry));
    if (run && isSame) {
      run.earliest = entry;
      run.count += 1;
    } else {
      runs.push({ latest: entry, earliest: entry, count: 1 });
    }
  }
  return runs;
}

function Entry({ run: { latest, earliest, count } }: { run: Run }) {
  const { text, details, isWarning } = describeAudit(latest);
  // Without an account it was somebody at the sign-in page, or a command on the server, which has no address.
  const who = latest.user_name ?? t(latest.ip ? "settings.audit.nobody" : "settings.audit.server");
  return (
    <div className="lg:grid lg:grid-cols-[15rem_1fr] lg:gap-5">
      <p className="flex items-baseline justify-between gap-3 text-small text-ink-3 lg:block">
        <span className="font-medium text-ink-2 lg:block">{who}</span>
        <span className="shrink-0">{formatDateTime(latest.at)}</span>
      </p>
      <div className="mt-0.5 min-w-0 lg:mt-0">
        <p className={cx("flex items-start gap-1.5 [overflow-wrap:anywhere]", isWarning && "text-danger")}>
          {isWarning && <Icon name="alert" className="mt-[3px] size-4" />}
          <span>
            {text}
            {count > 1 && (
              <span className="text-ink-3">
                {" "}
                {t("settings.audit.times", { count, since: insideSentence(formatDateTime(earliest.at)) })}
              </span>
            )}
          </span>
        </p>
        {details.length > 0 && (
          <ul className="mt-1 space-y-0.5 text-small text-ink-2">
            {details.map((detail) => (
              <li key={detail} className="[overflow-wrap:anywhere]">
                {detail}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
