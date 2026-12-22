import type { ButtonHTMLAttributes } from "react";
import { cx } from "@/lib/cx";
import { iconButtonClass } from "./button-class";
import { Icon, type IconName } from "./icons";

interface IconButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "children" | "aria-label"> {
  icon: IconName;
  /** Read out by a screen reader and shown as a tooltip. */
  label: string;
}

export function IconButton({ icon, label, className, type = "button", ...rest }: IconButtonProps) {
  return (
    <button type={type} aria-label={label} title={label} className={cx(iconButtonClass, className)} {...rest}>
      <Icon name={icon} className="size-6 lg:size-5" />
    </button>
  );
}
