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
  /** A plain sentence under the control; an error takes its place. */
  hint?: ReactNode;
  children: ReactNode;
}

/** Text under a control, connected with it by `describedBy`. */
function Field({ id, label, error, hint, children }: FieldProps) {
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-small font-medium text-ink-2">
        {label}
      </label>
      {children}
      {error ? (
        <p id={`${id}-error`} className="mt-1.5 flex gap-1.5 text-small text-danger">
          <Icon name="alert" className="mt-px size-4" />
          {error}
        </p>
      ) : (
        hint && (
          <p id={`${id}-hint`} className="mt-1.5 text-small text-ink-3">
            {hint}
          </p>
        )
      )}
    </div>
  );
}

const describedBy = (id: string, error: unknown, hint: unknown) =>
  error ? `${id}-error` : hint ? `${id}-hint` : undefined;

interface TextFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string | null;
  hint?: ReactNode;
  /** Printed after the control: "soat", "kun". */
  unit?: string;
}

export function TextField({ label, error, hint, unit, className, ...rest }: TextFieldProps) {
  const id = useId();
  const input = (
    <input
      id={id}
      className={cx(CONTROL, outline(Boolean(error)), className)}
      aria-invalid={error ? true : undefined}
      aria-describedby={describedBy(id, error, hint)}
      {...rest}
    />
  );
  return (
    <Field id={id} label={label} error={error} hint={hint}>
      {unit ? (
        <div className="flex items-center gap-2.5">
          {input}
          <span className="text-ink-2">{unit}</span>
        </div>
      ) : (
        input
      )}
    </Field>
  );
}

/** Password with a button that shows what was typed: on a phone keyboard mistakes are easy and invisible. */
export function PasswordField({ label, error, hint, ...rest }: Omit<TextFieldProps, "type" | "className" | "unit">) {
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
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy(id, error, hint)}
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

interface SelectOption {
  value: string;
  label: string;
  /** Options with the same group that follow each other stand under its name. */
  group?: string;
}

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label: string;
  /** Without a frame and a visible label: for a side choice inside a card, such as sorting. */
  plain?: boolean;
  /** Only read out: what stands beside the list, such as an emoji, already shows what the choice is about. */
  hideLabel?: boolean;
  options: readonly SelectOption[];
  error?: string | null;
  hint?: ReactNode;
}

const PLAIN_SELECT = "h-11 rounded-control bg-transparent text-small font-medium text-ink-2";

/** Native list: phones open their own large picker for it. For several choices see components/filters. */
export function Select(props: SelectProps) {
  const { label, plain = false, hideLabel = plain, options, error, hint, className, ...rest } = props;
  const id = useId();
  const list = (
    <div className={cx("relative", plain && "inline-block")}>
      <select
        id={id}
        className={cx(
          plain ? `${PLAIN_SELECT} pr-6` : `${CONTROL} ${outline(Boolean(error))} pr-10`,
          "appearance-none truncate",
        )}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, error, hint)}
        {...rest}
      >
        {inGroups(options)}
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
  if (hideLabel) {
    return (
      <div className={className}>
        <label htmlFor={id} className="sr-only">
          {label}
        </label>
        {list}
      </div>
    );
  }
  return (
    <div className={className}>
      <Field id={id} label={label} error={error} hint={hint}>
        {list}
      </Field>
    </div>
  );
}

/** Neighbours of one group are put together under its name. */
function inGroups(options: readonly SelectOption[]): ReactNode[] {
  const runs: SelectOption[][] = [];
  for (const option of options) {
    const run = runs.at(-1);
    if (run && run[0]?.group === option.group) run.push(option);
    else runs.push([option]);
  }
  return runs.map((run) => {
    const [first] = run;
    const items = run.map(({ value, label }) => (
      <option key={value} value={value}>
        {label}
      </option>
    ));
    return first?.group === undefined ? (
      items
    ) : (
      <optgroup key={`${first.group} ${first.value}`} label={first.group}>
        {items}
      </optgroup>
    );
  });
}
