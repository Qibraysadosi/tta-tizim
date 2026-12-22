import { TextField } from "@/components/ui/fields";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { type Day, isDay, today } from "@/lib/dates";
import { type Filters, PERIODS } from "@/lib/filters";

export type PeriodChoice = Pick<Filters, "period" | "from" | "to">;

interface PeriodFieldsProps {
  value: PeriodChoice;
  /** First day with data: the calendar offers nothing earlier. */
  firstDay?: Day | null;
  onChange: (choice: PeriodChoice) => void;
}

/** Named periods and, for "Boshqa davr", two dates. */
export function PeriodFields({ value, firstDay, onChange }: PeriodFieldsProps) {
  const limits = { min: firstDay ?? undefined, max: today() };

  const setDay = (name: "from" | "to", day: string) => {
    // The browser reports an empty value while a date is being typed.
    if (!isDay(day)) return;
    const next: PeriodChoice = { ...value, period: "custom", [name]: day };
    // A start after the end moves the other date along instead of showing an error.
    if (next.from > next.to) next[name === "from" ? "to" : "from"] = day;
    onChange(next);
  };

  return (
    <div>
      <div role="group" aria-label={t("filter.period")} className="grid grid-cols-3 gap-1.5">
        {PERIODS.map((period) => (
          <button
            key={period}
            type="button"
            aria-pressed={period === value.period}
            onClick={() => onChange({ ...value, period })}
            className={cx(
              "min-h-11 rounded-control border px-1 text-small lg:min-h-9",
              period === "custom" && "col-span-3",
              period === value.period
                ? "border-accent bg-accent-soft font-semibold text-accent"
                : "border-rule font-medium hover:bg-sunken",
            )}
          >
            {t(`period.${period}`)}
          </button>
        ))}
      </div>
      {value.period === "custom" && (
        <div className="mt-3 grid grid-cols-2 gap-3">
          {(["from", "to"] as const).map((name) => (
            <TextField
              key={name}
              type="date"
              label={t(`period.${name}`)}
              value={value[name]}
              {...limits}
              onChange={(event) => setDay(name, event.target.value)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
