import {
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
  useId,
  useState,
} from "react";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { Icon } from "./icons";
import { IconButton } from "./IconButton";

/** 16 px text: with anything smaller iOS zooms the page when the field gets focus. */
const BOX =
  "w-full rounded-control border bg-sheet px-3 text-[1rem] text-ink placeholder:text-ink-3 " +
  "disabled:opacity-55 lg:text-body";

const CONTROL = `${BOX} h-12 lg:h-10`;

const outline = (invalid: boolean) => (invalid ? "border-danger" : "border-rule-strong");

interface Explained {
  label: string;
  error?: string | null;
  /** What to write or what the choice changes. Gives way to an error. */
  hint?: ReactNode;
}

function Field({ id, label, error, hint, children }: Explained & { id: string; children: ReactNode }) {
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-small font-medium text-ink-2">
        {label}
      </label>
      {children}
      {error ? (
        <p id={`${id}-text`} className="mt-1.5 flex gap-1.5 text-small text-danger">
          <Icon name="alert" className="mt-px size-4" />
          {error}
        </p>
      ) : (
        hint && (
          <p id={`${id}-text`} className="mt-1.5 text-small text-ink-3">
            {hint}
          </p>
        )
      )}
    </div>
  );
}

/** Connects a control with the line under it. */
const explained = (id: string, { error, hint }: Pick<Explained, "error" | "hint">) => ({
  "aria-invalid": error ? true : undefined,
  "aria-describedby": error || hint ? `${id}-text` : undefined,
});

interface TextFieldProps extends InputHTMLAttributes<HTMLInputElement>, Explained {
  label: string;
}

export function TextField({ label, error, hint, className, ...rest }: TextFieldProps) {
  const id = useId();
  return (
    <Field id={id} label={label} error={error} hint={hint}>
      <input
        id={id}
        className={cx(CONTROL, outline(Boolean(error)), className)}
        {...explained(id, { error, hint })}
        {...rest}
      />
    </Field>
  );
}

interface TextAreaProps extends TextareaHTMLAttributes<HTMLTextAreaElement>, Explained {
  label: string;
}

/** Several lines of text, or a list with one entry per line. */
export function TextArea({ label, error, hint, className, rows = 4, ...rest }: TextAreaProps) {
  const id = useId();
  return (
    <Field id={id} label={label} error={error} hint={hint}>
      <textarea
        id={id}
        rows={rows}
        className={cx(BOX, "block py-2.5 lg:py-2", outline(Boolean(error)), className)}
        {...explained(id, { error, hint })}
        {...rest}
      />
    </Field>
  );
}

interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "type"> {
  label: ReactNode;
  hint?: ReactNode;
}

/** One yes-or-no choice. The whole line can be tapped. */
export function Checkbox({ label, hint, className, ...rest }: CheckboxProps) {
  const id = useId();
  return (
    <label
      className={cx(
        "flex min-h-11 cursor-pointer items-start gap-3 py-2.5 has-[:disabled]:cursor-not-allowed has-[:disabled]:opacity-55",
        "lg:min-h-9 lg:py-1.5",
        className,
      )}
    >
      <input
        type="checkbox"
        aria-labelledby={`${id}-label`}
        aria-describedby={hint ? `${id}-hint` : undefined}
        className="mt-0.5 size-[1.125rem] shrink-0"
        {...rest}
      />
      <span className="min-w-0 flex-1">
        <span id={`${id}-label`}>{label}</span>
        {hint && (
          <span id={`${id}-hint`} className="block text-small text-ink-3">
            {hint}
          </span>
        )}
      </span>
    </label>
  );
}

/** Password with a button that shows what was typed: on a phone keyboard mistakes are easy and invisible. */
export function PasswordField({ label, error, hint, ...rest }: Omit<TextFieldProps, "type" | "className">) {
  const id = useId();
  const [shown, setShown] = useState(false);
  return (
    <Field id={id} label={label} error={error} hint={hint}>
      <div className="relative">
        <input
          id={id}
          type={shown ? "text" : "password"}
          className={cx(CONTROL, outline(Boolean(error)), "pr-12")}
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          {...explained(id, { error, hint })}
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

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement>, Explained {
  label: string;
  /** Without a frame and a visible label: for a side choice inside a card, such as sorting. */
  plain?: boolean;
  options: readonly { value: string; label: string }[];
}

const PLAIN_SELECT = "h-11 rounded-control bg-transparent text-small font-medium text-ink-2";

/** Native list: phones open their own large picker for it. For several choices see components/filters. */
export function Select({ label, error, hint, plain = false, options, className, ...rest }: SelectProps) {
  const id = useId();
  const list = (
    <div className={cx("relative", plain && "inline-block")}>
      <select
        id={id}
        className={cx(
          plain ? `${PLAIN_SELECT} pr-6` : `${CONTROL} ${outline(Boolean(error))} pr-10`,
          "appearance-none truncate",
        )}
        {...explained(id, { error, hint })}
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
  );
  return (
    <div className={className}>
      {plain ? (
        <>
          <label htmlFor={id} className="sr-only">
            {label}
          </label>
          {list}
        </>
      ) : (
        <Field id={id} label={label} error={error} hint={hint}>
          {list}
        </Field>
      )}
    </div>
  );
}
