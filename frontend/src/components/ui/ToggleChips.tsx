import { useEffect, useRef } from "react";
import { cx } from "@/lib/cx";
import { Icon, type IconName } from "./icons";

export interface ToggleChip<Value extends string> {
  value: Value;
  label: string;
  icon?: IconName;
  /** Colour of the icon, for example that of a lead status. */
  iconClass?: string;
}

interface ToggleChipsProps<Value extends string> {
  /** Says what the chips choose; read out by a screen reader. */
  label: string;
  chips: readonly ToggleChip<Value>[];
  selected: readonly Value[];
  onChange: (selected: Value[]) => void;
}

/**
 * Quick filters above a list: every tap is applied at once, any number can be on. One swiped line on a phone, so that
 * the list starts high on the screen; all of them in view on the wide layout.
 */
export function ToggleChips<Value extends string>({ label, chips, selected, onChange }: ToggleChipsProps<Value>) {
  const line = useRef<HTMLDivElement>(null);

  // A link may switch on a chip that stands outside the screen: then nothing would say why the list is so short.
  useEffect(() => {
    const first = line.current?.querySelector<HTMLElement>("[aria-pressed=true]");
    if (line.current && first) line.current.scrollLeft = first.offsetLeft - 16;
  }, []);

  return (
    <div
      ref={line}
      role="group"
      aria-label={label}
      className="relative flex gap-2 overflow-x-auto px-4 py-0.5 [mask-image:linear-gradient(to_right,transparent,black_1rem,black_calc(100%-1.25rem),transparent)] [scrollbar-width:none] lg:flex-wrap lg:gap-1.5 lg:overflow-visible lg:px-5 lg:[mask-image:none]"
    >
      {chips.map(({ value, label: name, icon, iconClass }) => {
        const isOn = selected.includes(value);
        return (
          <button
            key={value}
            type="button"
            aria-pressed={isOn}
            onClick={() => onChange(isOn ? selected.filter((other) => other !== value) : [...selected, value])}
            className={cx(
              "flex min-h-11 shrink-0 items-center gap-1.5 rounded-control border px-3 text-small lg:min-h-9 lg:px-2.5",
              isOn
                ? "border-accent bg-accent-soft font-semibold text-accent"
                : "border-rule font-medium hover:bg-sunken",
            )}
          >
            {icon && <Icon name={icon} className={cx("size-3.5", !isOn && iconClass)} strokeWidth={2.75} />}
            {name}
          </button>
        );
      })}
    </div>
  );
}
