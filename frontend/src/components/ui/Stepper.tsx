import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { Icon } from "./icons";

export interface StepperOption {
  value: string;
  label: string;
  /** Second, smaller line: the dates of "O'tgan hafta", the weekday of "20-dekabr". */
  note?: string;
}

interface StepperProps {
  /** Says what is being chosen; read out by a screen reader. */
  label: string;
  /** Newest first, as people look for it. */
  options: readonly StepperOption[];
  value: string;
  onChange: (value: string) => void;
  className?: string;
}

/** An option in one line: "O'tgan hafta, 14–20-dekabr". */
const optionText = ({ label, note }: StepperOption) => (note ? `${label}, ${note}` : label);

/**
 * One of many days, weeks or months. The neighbours, which are wanted most often, are one tap away; a tap on the name
 * opens the list of all, on a phone its own large picker.
 */
export function Stepper({ label, options, value, onChange, className }: StepperProps) {
  const position = options.findIndex((option) => option.value === value);
  const current = options[position];

  const arrow = (side: "left" | "right", target: StepperOption | undefined, name: string) => (
    <button
      type="button"
      aria-label={name}
      title={target && optionText(target)}
      // Not `disabled`: at the end of the list the keyboard would lose its place
      aria-disabled={!target}
      onClick={() => target && onChange(target.value)}
      className={cx(
        "flex w-12 shrink-0 items-center justify-center text-ink-2 hover:bg-sunken hover:text-ink focus-visible:-outline-offset-2",
        "active:bg-sunken aria-disabled:cursor-default aria-disabled:bg-transparent aria-disabled:text-rule lg:w-10",
        side === "left" ? "rounded-l-control" : "rounded-r-control",
      )}
    >
      <Icon name={side === "left" ? "chevron-left" : "chevron-right"} strokeWidth={2} />
    </button>
  );

  return (
    <div
      role="group"
      aria-label={label}
      className={cx("flex h-12 rounded-control border border-rule-strong bg-sheet lg:h-10", className)}
    >
      {arrow("left", options[position + 1], t("stepper.previous", { name: label }))}
      <div className="relative flex min-w-0 flex-1 items-center justify-center border-x border-rule px-7 hover:bg-sunken has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:-outline-offset-2 has-[:focus-visible]:outline-accent">
        <span aria-hidden="true" className="min-w-0 text-center leading-5">
          <span className="block truncate font-semibold">{current?.label}</span>
          {current?.note && <span className="block truncate text-caption text-ink-2">{current.note}</span>}
        </span>
        <Icon name="chevron-down" className="absolute right-2 size-3.5 text-ink-3" strokeWidth={2.25} />
        {/* Unseen, but it is what is tapped, focused and read out: a browser draws the chosen option in one line only */}
        <select
          aria-label={label}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="absolute inset-0 w-full cursor-pointer text-[1rem] opacity-0"
        >
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {optionText(option)}
            </option>
          ))}
        </select>
      </div>
      {arrow("right", options[position - 1], t("stepper.next", { name: label }))}
    </div>
  );
}
