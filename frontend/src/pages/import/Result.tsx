import { useState } from "react";
import { Link } from "react-router-dom";
import { type ImportKind, useMeta } from "@/api/meta";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/icons";
import { useCan } from "@/hooks/useAuth";
import { t, tn, type MessageKey } from "@/i18n";
import { cx } from "@/lib/cx";
import { formatNumber } from "@/lib/format";
import type { BatchDetail } from "./api";
import { countDropped, describeResult, type Fact, workMissing } from "./facts";
import { groupProblems, type ProblemGroup } from "./problems";

/** What an import has done: the answer in one sentence, the four counters, what needs attention, the rows with errors. */
export function Result({ batch, kind }: { batch: BatchDetail; kind: ImportKind }) {
  const { data: meta } = useMeta();
  // Once the other file is loaded too, the result of the first one has nothing to add
  const isHalf = kind === "telegram" && meta?.has_work === false && meta.first_day !== null;
  const facts = [...(isHalf ? [workMissing] : []), ...describeResult(kind, batch.summary)];
  const isNothingNew = batch.rows_new + batch.rows_updated + countDropped(batch.summary) === 0;
  const hasErrors = batch.rows_error > 0;
  const nothingNew = t(hasErrors ? "import.done.nothing_new.errors" : "import.done.nothing_new.text");
  const rows = tn(kind === "telegram" ? "import.done.messages" : "import.done.rows", batch.rows_total);
  return (
    <>
      <Card>
        <div className="flex items-start gap-3">
          {isNothingNew && hasErrors ? (
            <Icon name="alert" className="mt-0.5 size-6 text-warn" />
          ) : (
            <Icon name="check" className="mt-0.5 size-6 text-success" strokeWidth={2.25} />
          )}
          <div className="min-w-0 space-y-1">
            <h2 className="text-title font-semibold">
              {isNothingNew ? t("import.done.nothing_new") : t(`import.done.${kind}`)}
            </h2>
            <p className="text-ink-2">{isNothingNew ? `${rows}. ${nothingNew}` : `${rows}:`}</p>
          </div>
        </div>
        <Counters batch={batch} />
      </Card>
      {facts.length > 0 && <Facts facts={facts} />}
      <Problems batch={batch} kind={kind} />
    </>
  );
}

/** Every row of the file is in exactly one of these four. */
function Counters({ batch }: { batch: BatchDetail }) {
  const counters = [
    { label: t("import.column.new"), value: batch.rows_new },
    { label: t("import.column.updated"), value: batch.rows_updated },
    { label: t("import.column.unchanged"), value: batch.rows_skipped },
    { label: t("import.column.error"), value: batch.rows_error, isBad: batch.rows_error > 0 },
  ];
  return (
    <dl className="mt-4 grid grid-cols-4 gap-x-2 border-t border-rule pt-3.5 sm:gap-x-4 lg:max-w-2xl">
      {counters.map(({ label, value, isBad = false }) => (
        <div key={label} className="flex min-w-0 flex-col-reverse justify-end">
          <dt className="text-caption text-ink-2 sm:text-small">{label}</dt>
          <dd className={cx("text-figure-sm font-semibold tracking-tight", isBad && "text-danger")}>
            {formatNumber(value)}
          </dd>
        </div>
      ))}
    </dl>
  );
}

/** Sentences about the file. What the owner can put right stands first, with the page where it is done. */
function Facts({ facts }: { facts: readonly Fact[] }) {
  const canManage = useCan()("settings:manage");
  const ordered = [...facts.filter(({ isWarning }) => isWarning), ...facts.filter(({ isWarning }) => !isWarning)];
  return (
    <Card title={t("import.facts")}>
      <ul className="space-y-3">
        {ordered.map(({ key, text, isWarning, fix }) => (
          <li key={key} className="flex items-start gap-2.5">
            {isWarning ? (
              <Icon name="alert" className="mt-[3px] size-4 text-warn" strokeWidth={2} />
            ) : (
              <span aria-hidden="true" className="mx-[5px] mt-[8px] size-1.5 shrink-0 rounded-full bg-ink-3" />
            )}
            <div className="min-w-0">
              <p className={cx("[overflow-wrap:anywhere]", !isWarning && "text-ink-2")}>{text}</p>
              {fix && (fix.to.startsWith("/sozlamalar") ? canManage : true) && (
                <Link
                  to={fix.to}
                  className="-mb-2 inline-flex min-h-11 items-center font-medium text-accent underline underline-offset-2"
                >
                  {fix.label}
                </Link>
              )}
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}

const SHOWN_ROWS = 30;

/** The rows with a problem, by reason; the numbers are those the owner sees in Excel. */
export function Problems({ batch, kind }: { batch: BatchDetail; kind: ImportKind }) {
  const groups = groupProblems(batch.errors, kind);
  if (groups.length === 0) return null;
  const isTelegram = kind === "telegram";
  return (
    <Card
      title={t("import.problems")}
      note={t(isTelegram ? "import.problems.note.telegram" : "import.problems.note")}
      flush
    >
      <ul className="border-t border-rule">
        {groups.map((group) => (
          <li key={group.key} className="border-b border-rule px-4 py-3 last:border-b-0 lg:px-5">
            <ProblemItem group={group} rowsText={isTelegram ? "import.problems.messages" : "import.problems.rows"} />
          </li>
        ))}
      </ul>
      {batch.errors.length >= MAX_LISTED && (
        <p className="border-t border-rule px-4 py-3 text-small text-ink-3 lg:px-5">
          {tn("import.problems.capped", MAX_LISTED)}
        </p>
      )}
    </Card>
  );
}

/** The API keeps no more problems of one import. */
const MAX_LISTED = 500;

function ProblemItem({ group, rowsText }: { group: ProblemGroup; rowsText: MessageKey }) {
  const [showsAll, setShowsAll] = useState(false);
  const { text, place, isRefused, rows } = group;
  const shown = showsAll ? rows : rows.slice(0, SHOWN_ROWS);
  return (
    <div className="space-y-1.5">
      <div className="flex items-start justify-between gap-3">
        <p className="min-w-0 font-medium">
          {text}
          {place && <span className="font-normal text-ink-3"> {place}</span>}
        </p>
        {isRefused !== null && (
          <Badge tone={isRefused ? "danger" : "neutral"}>
            {t(isRefused ? "import.problems.refused" : "import.problems.accepted")}
          </Badge>
        )}
      </div>
      {rows.length > 0 && (
        <p className="text-small text-ink-2 [overflow-wrap:anywhere]">
          {t(rowsText, { rows: shown.join(", ") })}
          {shown.length < rows.length && (
            <>
              {", "}
              <button
                type="button"
                className="font-medium text-accent underline underline-offset-2"
                onClick={() => setShowsAll(true)}
              >
                {tn("import.problems.more", rows.length - shown.length)}
              </button>
            </>
          )}
        </p>
      )}
    </div>
  );
}
