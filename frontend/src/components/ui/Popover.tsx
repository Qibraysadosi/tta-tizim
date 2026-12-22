import { type ReactNode, useEffect, useId, useRef, useState } from "react";
import { cx } from "@/lib/cx";

interface TriggerProps {
  onClick: () => void;
  "aria-expanded": boolean;
  "aria-haspopup": "dialog";
  "aria-controls": string;
}

interface PopoverProps {
  /** Names the panel for a screen reader. */
  label: string;
  /** Draws the button; spread the given properties on it. */
  trigger: (props: TriggerProps, open: boolean) => ReactNode;
  children: (close: () => void) => ReactNode;
  /** Side of the button the panel opens at. */
  side?: "below" | "above";
  className?: string;
}

/** Small panel tied to a button, for the wide layout. It closes on Esc, on a click elsewhere and when focus leaves. */
export function Popover({ label, trigger, children, side = "below", className }: PopoverProps) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const id = useId();

  useEffect(() => {
    const container = root.current;
    if (!open || !container) return;
    // The current choice, if the panel is a list of choices; otherwise its first control.
    const start = ["[aria-pressed=true]", "input, button, select, a[href]"]
      .map((selector) => panel.current?.querySelector<HTMLElement>(selector))
      .find(Boolean);
    start?.focus();
    const onPointerDown = (event: PointerEvent) => {
      if (!container.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", onPointerDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      // The focused field has gone together with the panel: the keyboard continues from the button.
      if (document.activeElement === document.body) {
        container.querySelector<HTMLElement>("[aria-haspopup]")?.focus();
      }
    };
  }, [open]);

  const close = () => setOpen(false);

  return (
    <div
      ref={root}
      className="relative"
      onKeyDown={(event) => {
        if (open && event.key === "Escape") close();
      }}
      onBlur={(event) => {
        // `relatedTarget` is null when the window itself loses focus: the panel stays open then.
        if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
    >
      {trigger(
        { onClick: () => setOpen(!open), "aria-expanded": open, "aria-haspopup": "dialog", "aria-controls": id },
        open,
      )}
      {open && (
        <div
          ref={panel}
          id={id}
          role="dialog"
          aria-label={label}
          // A click on a heading inside keeps the focus in the panel, so that Esc still closes it
          tabIndex={-1}
          className={cx(
            "absolute left-0 z-40 flex max-h-[26rem] min-w-[17rem] animate-fade-in flex-col overflow-hidden rounded-sheet border border-rule bg-raised shadow-float",
            side === "below" ? "top-full mt-1.5" : "bottom-full mb-1.5",
            className,
          )}
        >
          {children(close)}
        </div>
      )}
    </div>
  );
}
