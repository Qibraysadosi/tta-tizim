import { type ReactNode, useId } from "react";
import { cx } from "@/lib/cx";

export interface Choice<Value extends string> {
  value: Value;
  label: string;
  /** What follows from this answer. */
  text?: ReactNode;
}

interface ChoiceCardsProps<Value extends string> {
  /** The question itself. */
  label: string;
  /** Shown above the answers; otherwise only read out. */
  showLabel?: boolean;
  choices: readonly Choice<Value>[];
  value: Value | null;
  onChange: (value: Value) => void;
}

/** A question whose answers need a sentence each: every answer is a row of its own, large enough for a thumb. */
export function ChoiceCards<Value extends string>(props: ChoiceCardsProps<Value>) {
  const { label, showLabel = false, choices, value, onChange } = props;
  const name = useId();
  return (
    <fieldset>
      <legend className={showLabel ? "mb-2 text-lead font-semibold" : "sr-only"}>{label}</legend>
      <div className="divide-y divide-rule overflow-hidden rounded-control border border-rule-strong">
        {choices.map((choice) => {
          const isChosen = choice.value === value;
          return (
            <label
              key={choice.value}
              className={cx(
                "flex min-h-12 cursor-pointer items-start gap-3 px-3.5 py-3 has-[:focus-visible]:outline",
                "has-[:focus-visible]:outline-2 has-[:focus-visible]:-outline-offset-2 has-[:focus-visible]:outline-accent",
                isChosen ? "bg-accent-soft" : "hover:bg-sunken",
              )}
            >
              <input
                type="radio"
                name={name}
                value={choice.value}
                aria-labelledby={`${name}-${choice.value}`}
                aria-describedby={choice.text ? `${name}-${choice.value}-text` : undefined}
                checked={isChosen}
                onChange={() => onChange(choice.value)}
                className="mt-[3px] size-[1.125rem] shrink-0"
              />
              <span className="min-w-0">
                <span id={`${name}-${choice.value}`} className="block font-semibold">
                  {choice.label}
                </span>
                {choice.text && (
                  <span id={`${name}-${choice.value}-text`} className="mt-0.5 block text-small text-ink-2">
                    {choice.text}
                  </span>
                )}
              </span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
