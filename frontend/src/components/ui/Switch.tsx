import { type ReactNode, useId } from "react";
import { cx } from "@/lib/cx";

interface SwitchProps {
  label: string;
  /** What changes when it is on, in a plain sentence. */
  hint?: ReactNode;
  checked: boolean;
  onChange: (checked: boolean) => void;
  disabled?: boolean;
}

/** One yes-or-no setting: the whole line answers to a tap, so the thumb need not find the small switch. */
export function Switch({ label, hint, checked, onChange, disabled }: SwitchProps) {
  const id = useId();
  return (
    <label
      htmlFor={id}
      className={cx(
        "-mx-2 flex min-h-11 cursor-pointer items-start gap-4 rounded-control px-2 py-2 hover:bg-sunken",
        disabled && "cursor-not-allowed opacity-55",
      )}
    >
      <span className="min-w-0 flex-1 pt-0.5">
        <span id={`${id}-label`} className="block font-medium">
          {label}
        </span>
        {hint && (
          <span id={`${id}-hint`} className="mt-0.5 block text-small text-ink-2">
            {hint}
          </span>
        )}
      </span>
      <span className="relative mt-0.5 h-7 w-12 shrink-0">
        <input
          id={id}
          type="checkbox"
          role="switch"
          // Invisible, but as large as the drawn switch: a screen reader finds it under the finger.
          className="peer absolute inset-0 z-10 m-0 size-full cursor-[inherit] opacity-0"
          checked={checked}
          disabled={disabled}
          // The hint stands inside the label, so that a tap on it works, too; read out, it is a description.
          aria-labelledby={`${id}-label`}
          aria-describedby={hint ? `${id}-hint` : undefined}
          onChange={(event) => onChange(event.target.checked)}
        />
        <span
          aria-hidden="true"
          className={cx(
            "absolute inset-0 rounded-full border border-rule-strong bg-sheet transition-colors",
            "peer-checked:border-accent peer-checked:bg-accent peer-focus-visible:outline peer-focus-visible:outline-2",
            "peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent",
          )}
        />
        <span
          aria-hidden="true"
          className="absolute left-1 top-1 size-5 rounded-full bg-rule-strong transition-transform peer-checked:translate-x-5 peer-checked:bg-on-accent"
        />
      </span>
    </label>
  );
}
