import { useState } from "react";
import { useCreateReport } from "@/api/reports";
import { Button } from "@/components/ui/Button";
import { Stepper } from "@/components/ui/Stepper";
import { useToday } from "@/hooks/useToday";
import { t } from "@/i18n";
import type { Day } from "@/lib/dates";
import { choicesFor, type NewKind, usualChoice } from "./choices";

interface NewReportProps {
  kind: NewKind;
  /** First and last day with data. */
  firstDay: Day;
  lastDay: Day;
}

/** One kind of report: a tap on the button makes the usual one, the arrows go to the days, weeks or months before. */
export function NewReport({ kind, firstDay, lastDay }: NewReportProps) {
  const now = useToday();
  const report = useCreateReport();
  // Nothing is remembered until somebody chooses: tomorrow "yesterday" is another day.
  const [chosen, setChosen] = useState<Day | null>(null);
  const choices = choicesFor(kind, now, firstDay);
  const choice = choices.find(({ from }) => from === chosen) ?? usualChoice(choices, lastDay);
  if (!choice) return null;

  const { from, to } = choice;
  const make = () => report.mutate(kind === "daily_pdf" ? { kind, day: from } : { kind, from, to });
  const title = t(`reports.kind.${kind}`);
  const action = t(`reports.get.${kind}`);

  return (
    <li className="space-y-3 px-4 py-4 lg:flex lg:items-center lg:gap-4 lg:space-y-0 lg:px-5">
      <div className="min-w-0 flex-1">
        <h2 className="text-lead font-semibold">{title}</h2>
        <p className="text-small text-ink-3">{t(`reports.about.${kind}`)}</p>
      </div>
      <Stepper
        label={t(`reports.choose.${kind}`)}
        options={choices.map(({ label, note, from: value }) => ({ value, label, note }))}
        value={from}
        onChange={setChosen}
        className="lg:w-72"
      />
      <Button
        variant="primary"
        icon="download"
        className="w-full lg:w-52"
        aria-label={`${action}: ${title}`}
        busy={report.isPending}
        onClick={make}
      >
        {action}
      </Button>
    </li>
  );
}
