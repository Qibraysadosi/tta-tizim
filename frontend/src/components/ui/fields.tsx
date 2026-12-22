import { type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, useId, useState } from "react";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { Icon } from "./icons";
import { IconButton } from "./IconButton";

/** 16 px text: with anything smaller iOS zooms the page when the field gets focus. */
const CONTROL =
  "h-12 w-full rounded-control border bg-sheet px-3 text-[1rem] text-ink placeholder:text-ink-3 " +
  "disabled:opacity-55 lg:h-10 lg:text-body";

const outline = (invalid: boolean) => (invalid ? "border-danger" : "border-rule-strong");

interface FieldProps {
  id: string;
  label: string;
  error?: string | null;
  children: ReactNode;
}

function Field({ id, label, error, children }: FieldProps) {
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-small font-medium text-ink-2">
        {label}
      </label>
      {children}
      {error && (
        <p id={`${id}-error`} className="mt-1.5 flex gap-1.5 text-small text-danger">
          <Icon name="alert" className="mt-px size-4" />
          {error}
        </p>
      )}
    </div>
  );
}

interface TextFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string | null;
}

export function TextField({ label, error, className, ...rest }: TextFieldProps) {
  const id = useId();
  return (
    <Field id={id} label={label} error={error}>
      <input
        id={id}
        className={cx(CONTROL, outline(Boolean(error)), className)}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-error` : undefined}
        {...rest}
      />
    </Field>
  );
}

/** Password with a button that shows what was typed: on a phone keyboard mistakes are easy and invisible. */
export function PasswordField({ label, error, ...rest }: Omit<TextFieldProps, "type" | "className">) {
  const id = useId();
  const [shown, setShown] = useState(false);
  return (
    <Field id={id} label={label} error={error}>
      <div className="relative">
        <input
          id={id}
          type={shown ? "text" : "password"}
          className={cx(CONTROL, outline(Boolean(error)), "pr-12")}
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${id}-error` : undefined}
          {...rest}
        />
        <IconButton
          icon={shown ? "eye-off" : "eye"}
          label={t(shown ? "auth.hide_password" : "auth.show_password")}
          className="absolute right-0.5 top-0.5 lg:right-0 lg:top-0"
          onClick={() => setShown(!shown)}
        />
      </div>
    </Field>
  );
}

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label: string;
  /** Without a frame and a visible label: for a side choice inside a card, such as sorting. */
  plain?: boolean;
  options: readonly { value: string; label: string }[];
}

const PLAIN_SELECT = "h-11 rounded-control bg-transparent text-small font-medium text-ink-2";

/** Native list: phones open their own large picker for it. For several choices see components/filters. */
export function Select({ label, plain = false, options, className, ...rest }: SelectProps) {
  const id = useId();
  return (
    <div className={className}>
      <label htmlFor={id} className={plain ? "sr-only" : "mb-1.5 block text-small font-medium text-ink-2"}>
        {label}
      </label>
      <div className={cx("relative", plain && "inline-block")}>
        <select
          id={id}
          className={cx(plain ? `${PLAIN_SELECT} pr-6` : `${CONTROL} ${outline(false)} pr-10`, "appearance-none truncate")}
          {...rest}
        >
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <Icon
          name="chevron-down"
          className={cx(
            "pointer-events-none absolute top-1/2 -translate-y-1/2 text-ink-3",
            plain ? "right-1 size-3.5" : "right-3 size-4",
          )}
        />
      </div>
    </div>
  );
}
