import type { ButtonHTMLAttributes } from "react";
import { cx } from "@/lib/cx";
import { type ButtonVariant, buttonClass } from "./button-class";
import { Icon, type IconName } from "./icons";

/** Grey but readable: a disabled button may say why, for example how long to wait. */
const DISABLED = "disabled:cursor-not-allowed disabled:border-rule disabled:bg-sunken disabled:text-ink-3";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  icon?: IconName;
  /** Shows a spinner and blocks repeated clicks while the action runs. */
  busy?: boolean;
}

export function Button({
  variant = "secondary",
  icon,
  busy = false,
  className,
  children,
  type = "button",
  onClick,
  ...rest
}: ButtonProps) {
  const shownIcon = busy ? "retry" : icon;
  return (
    <button
      type={type}
      className={buttonClass(variant, cx(busy ? "cursor-progress opacity-80" : DISABLED, className))}
      aria-busy={busy || undefined}
      // Not `disabled`: the browser would take the focus away, and somebody at a keyboard would lose the place
      aria-disabled={busy || undefined}
      onClick={busy ? (event) => event.preventDefault() : onClick}
      {...rest}
    >
      {shownIcon && <Icon name={shownIcon} className={busy ? "size-5 animate-spin" : "size-5"} />}
      {children}
    </button>
  );
}
