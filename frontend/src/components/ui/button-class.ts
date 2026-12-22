import { cx } from "@/lib/cx";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";

const VARIANTS: Record<ButtonVariant, string> = {
  primary: "bg-accent text-on-accent hover:bg-accent-strong active:bg-accent-strong",
  secondary: "border border-rule-strong bg-sheet text-ink hover:bg-sunken active:bg-sunken",
  ghost: "text-accent hover:bg-accent-soft active:bg-accent-soft",
  danger: "bg-danger text-on-danger hover:opacity-90 active:opacity-90",
};

/** Look of a button, also for links that act as one. 44 px high for a thumb, 40 px on the wide layout. */
export function buttonClass(variant: ButtonVariant = "secondary", className?: string): string {
  return cx(
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-control px-4 py-2 text-center text-body font-semibold",
    "transition-colors lg:min-h-10",
    VARIANTS[variant],
    className,
  );
}

/** Square button that shows only an icon. */
export const iconButtonClass =
  "inline-flex size-11 shrink-0 items-center justify-center rounded-control text-ink-2 transition-colors " +
  "hover:bg-sunken hover:text-ink active:bg-sunken disabled:opacity-45 lg:size-10";
