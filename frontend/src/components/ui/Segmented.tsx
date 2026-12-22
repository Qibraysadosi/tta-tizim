import { useId } from "react";
import { cx } from "@/lib/cx";
import { Icon, type IconName } from "./icons";

interface SegmentedProps<Value extends string> {
  /** Says what is being chosen; read out by a screen reader. */
  label: string;
  options: readonly { value: Value; label: string; icon?: IconName }[];
  value: Value;
  onChange: (value: Value) => void;
  /** Stretches the options over the full width. */
  wide?: boolean;
}

/** One choice of two to four, all visible: tabs of a card or a small setting. Arrow keys move between them. */
export function Segmented<Value extends string>({ label, options, value, onChange, wide }: SegmentedProps<Value>) {
  const name = useId();
  return (
    <fieldset
      className={cx(
        "min-w-0 max-w-full flex-wrap rounded-control bg-sunken p-0.5 ring-1 ring-inset ring-rule",
        wide ? "flex" : "inline-flex",
      )}
    >
      <legend className="sr-only">{label}</legend>
      {options.map((option) => (
        <label
          key={option.value}
          className={cx(
            "relative flex min-h-11 min-w-11 cursor-pointer items-center justify-center gap-1.5 rounded-[7px] px-3 text-small",
            "has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-accent lg:min-h-9",
            wide && "flex-1",
            option.value === value
              ? "bg-sheet font-semibold text-ink ring-1 ring-inset ring-rule-strong"
              : "font-medium text-ink-2 hover:text-ink",
          )}
        >
          <input
            type="radio"
            name={name}
            value={option.value}
            checked={option.value === value}
            onChange={() => onChange(option.value)}
            className="absolute inset-0 cursor-pointer opacity-0"
          />
          {option.icon && <Icon name={option.icon} className="size-4" />}
          {option.label}
        </label>
      ))}
    </fieldset>
  );
}
