import type { Schema } from "@/api/types";
import { datesOf, type Rules } from "@/components/match/explain";
import { Dialog } from "@/components/ui/Dialog";
import { t } from "@/i18n";

type RuleCounts = Schema<"MatchCounts">["rules"];

interface RulesHelpProps {
  open: boolean;
  onClose: () => void;
  /** How many of the people in the table each rule has found. */
  counts: RuleCounts;
  /** The dates and switches the owner has set. */
  settings: Rules;
}

/** The owner's rules (TZ 4.6) in plain words: what is compared, an invented example, and where a doubt comes from. */
export function RulesHelp({ open, onClose, counts, settings }: RulesHelpProps) {
  const dates = datesOf(settings);
  const found = (...rules: Schema<"MatchRule">[]) =>
    counts && t("vouchers.help.found", { count: rules.reduce((sum, rule) => sum + (counts[rule] ?? 0), 0) });

  const { q3_enabled: hasQ3, q3_only_incomplete: isQ3Narrow } = settings;
  const rules = [
    { code: "Q1", what: t("vouchers.help.Q1.what"), count: found("Q1"), check: t("vouchers.help.Q1.check") },
    { code: "Q2", what: t("vouchers.help.Q2.what", dates), count: found("Q2a", "Q2b"), check: t("vouchers.help.Q2.check") },
    {
      code: "Q3",
      what: t(isQ3Narrow ? "vouchers.help.Q3.only_incomplete" : "vouchers.help.Q3.what", dates),
      count: found("Q3"),
      // Without a surname there is none that could be another one
      check: t(`vouchers.help.Q3.${!hasQ3 ? "off" : isQ3Narrow ? "check_first_name" : "check"}`),
    },
  ] as const;

  return (
    <Dialog open={open} onClose={onClose} title={t("vouchers.help")}>
      <div className="px-4 pb-5 pt-4 sm:px-5">
        <p className="text-ink-2">{t("vouchers.help.intro")}</p>
        <ol>
          {rules.map(({ code, what, count, check }) => (
            <li key={code} className="mt-4 border-t border-rule pt-4">
              <h3 className="flex gap-2 font-semibold">
                <span className="w-7 shrink-0 text-accent">{code}</span>
                <span className="min-w-0 flex-1">{t(`vouchers.help.${code}`)}</span>
                {count && <span className="shrink-0 font-normal text-ink-3">{count}</span>}
              </h3>
              <div className="ml-9 mt-1 space-y-1.5 text-ink-2">
                <p>{what}</p>
                <p>
                  <span className="text-ink-3">{t("vouchers.help.example")}</span> {t(`vouchers.help.${code}.example`)}
                </p>
                <p className="rounded-control bg-warn-soft px-3 py-2 text-warn">{check}</p>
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
