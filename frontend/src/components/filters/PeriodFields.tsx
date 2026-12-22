import { useState } from "react";
import { TextField } from "@/components/ui/fields";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { useToday } from "@/hooks/useToday";
import { type Day, isDay } from "@/lib/dates";
import { type Filters, periodRange, PERIODS } from "@/lib/filters";

/** Nothing in the panel is older; the API refuses earlier days. */
const EARLIEST: Day = "2000-01-01";

export type PeriodChoice = Pick<Filters, "period" | "from" | "to">;

interface PeriodFieldsProps {
  value: PeriodChoice;
  /** First day with data: the calendar offers nothing earlier. */
  firstDay?: Day | null;
  onChange: (choice: PeriodChoice) => void;
}

/** What is being typed into one of the dates, and the other date as it was before. */
interface Typed {
  name: "from" | "to";
  text: string;
  other: Day;
}

/** Named periods and, for "Boshqa davr", two dates. */
export function PeriodFields({ value, firstDay, onChange }: PeriodFieldsProps) {
  const now = useToday();
  const limits = { min: firstDay ?? undefined, max: now };
  const [typed, setTyped] = useState<Typed | null>(null);

  const setDay = (name: Typed["name"], text: string) => {
    const other = typed?.name === name ? typed.other : value[name === "from" ? "to" : "from"];
    setTyped({ name, text, other });
    // While a date is being typed the browser reports an empty text, or a year such as 0002.
    if (!isDay(text) || text < EARLIEST) return;
    // A start after the end moves the other date along instead of showing an error. It is worked out from the
    // remembered date every time: "1" on the way to "12" must not leave the period in January.
    const isReversed = name === "from" ? text > other : text < other;
    const moved = isReversed ? text : other;
    onChange(name === "from" ? { period: "custom", from: text, to: moved } : { period: "custom", from: moved, to: text });
  };

  return (
    <div>
      <div role="group" aria-label={t("filter.period")} className="grid grid-cols-3 gap-1.5">
        {PERIODS.map((period) => (
          <button
            key={period}
            type="button"
            aria-pressed={period === value.period}
            onClick={() => onChange(period === "custom" ? { ...value, period } : { period, ...periodRange(period, now) })}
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
              value={typed?.name === name ? typed.text : value[name]}
              {...limits}
              onChange={(event) => setDay(name, event.target.value)}
              onBlur={() => setTyped(null)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
