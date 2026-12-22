import type { Schema } from "@/api/types";
import { Dialog } from "@/components/ui/Dialog";
import { t } from "@/i18n";

type RuleCounts = Schema<"MatchCounts">["rules"];

interface RulesHelpProps {
  open: boolean;
  onClose: () => void;
  /** How many of the people in the table each rule has found. */
  counts: RuleCounts;
}

/** The owner's rules (TZ 4.6) in plain words: what is compared, an invented example, and where a doubt comes from. */
export function RulesHelp({ open, onClose, counts }: RulesHelpProps) {
  const found = (...rules: Schema<"MatchRule">[]) =>
    counts && t("vouchers.help.found", { count: rules.reduce((sum, rule) => sum + (counts[rule] ?? 0), 0) });

  const rules = [
    { code: "Q1", count: found("Q1"), check: t("vouchers.help.Q1.check") },
    { code: "Q2", count: found("Q2a", "Q2b"), check: null },
    { code: "Q3", count: found("Q3"), check: t("vouchers.help.Q3.check") },
  ] as const;

  return (
    <Dialog open={open} onClose={onClose} title={t("vouchers.help")}>
      <div className="px-4 pb-5 pt-4 sm:px-5">
        <p className="text-ink-2">{t("vouchers.help.intro")}</p>
        <ol>
          {rules.map(({ code, count, check }) => (
            <li key={code} className="mt-4 border-t border-rule pt-4">
              <h3 className="flex gap-2 font-semibold">
                <span className="w-7 shrink-0 text-accent">{code}</span>
                <span className="min-w-0 flex-1">{t(`vouchers.help.${code}`)}</span>
                {count && <span className="shrink-0 font-normal text-ink-3">{count}</span>}
              </h3>
              <div className="ml-9 mt-1 space-y-1.5 text-ink-2">
                <p>{t(`vouchers.help.${code}.what`)}</p>
                <p>
                  <span className="text-ink-3">{t("vouchers.help.example")}</span> {t(`vouchers.help.${code}.example`)}
                </p>
                {check && <p className="rounded-control bg-warn-soft px-3 py-2 text-warn">{check}</p>}
              </div>
            </li>
          ))}
        </ol>
        <dl className="mt-4 space-y-3 border-t border-rule pt-4">
          {(["phone", "several"] as const).map((topic) => (
            <div key={topic}>
              <dt className="font-semibold">{t(`vouchers.help.${topic}`)}</dt>
              <dd className="text-ink-2">{t(`vouchers.help.${topic}.text`)}</dd>
            </div>
          ))}
        </dl>
      </div>
    </Dialog>
  );
}
