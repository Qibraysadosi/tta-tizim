import { useId } from "react";
import { cx } from "@/lib/cx";
import { formatNumber } from "@/lib/format";

export interface CounterTab<Value extends string> {
  value: Value;
  label: string;
  /** null while it is loading, or when it cannot be told. */
  count: number | null;
  /** A square in the colour that this group has in the table and in the bar below. */
  mark?: "success" | "warn" | "danger";
}

interface CounterTabsProps<Value extends string> {
  /** Says what the figures choose; read out by a screen reader. */
  label: string;
  tabs: readonly CounterTab<Value>[];
  value: Value;
  onChange: (value: Value) => void;
}

/** The marks of the statuses: unlike the text tones they stay apart for a colour-blind reader. */
const MARK = { success: "bg-keladi", warn: "bg-oylayapti", danger: "bg-rad-etdi" };

/**
 * Figures that are also the switch of the list below them: a tap on "Yo'q 62" shows those 62. Put it first into a
 * `<Card flush>`: like an index tab of the register, the chosen figure has the colour of the sheet and joins it.
 */
export function CounterTabs<Value extends string>({ label, tabs, value, onChange }: CounterTabsProps<Value>) {
  const name = useId();
  return (
    // One pixel over what follows, also over a frozen table header (z-10): the chosen tab covers the line at the top of
    // a list and so joins it
    <fieldset className="relative z-[11] -mb-px -mt-2 flex w-full min-w-0 bg-sunken">
      <legend className="sr-only">{label}</legend>
      {tabs.map((tab) => (
        <label
          key={tab.value}
          className={cx(
            "relative flex min-w-0 flex-auto cursor-pointer flex-col px-3 pb-2.5 pt-3 [&+&]:border-l",
            "has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:-outline-offset-2",
            "has-[:focus-visible]:outline-accent lg:flex-1 lg:px-5 lg:pb-3 lg:pt-4",
            tab.value === value
              ? "border-rule bg-sheet before:absolute before:inset-x-0 before:top-0 before:h-[3px] before:bg-accent"
              : "border-b border-rule hover:bg-tabs",
          )}
        >
          <input
            type="radio"
            name={name}
            value={tab.value}
            checked={tab.value === value}
            onChange={() => onChange(tab.value)}
            className="absolute inset-0 cursor-pointer opacity-0"
          />
          <span className="text-figure-sm font-semibold tracking-tight lg:text-figure">{formatNumber(tab.count)}</span>
          <span
            className={cx(
              "mt-0.5 flex items-start gap-1.5 text-small",
              tab.value === value ? "font-semibold text-ink" : "font-medium text-ink-2",
            )}
          >
            {tab.mark && <span className={cx("mt-1 size-2.5 shrink-0 rounded-[2px]", MARK[tab.mark])} />}
            {tab.label}
          </span>
        </label>
      ))}
    </fieldset>
  );
}
