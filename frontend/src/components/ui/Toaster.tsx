import { useEffect, useRef, useSyncExternalStore } from "react";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { dismissToast, getToasts, subscribeToasts } from "@/lib/toast";
import { Icon } from "./icons";
import { IconButton } from "./IconButton";

/** Draws the messages of src/lib/toast.ts, above the bottom navigation on a phone. One per application. */
export function Toaster() {
  const toasts = useSyncExternalStore(subscribeToasts, getToasts);
  const box = useRef<HTMLDivElement>(null);
  const count = toasts.length;

  // An open <dialog> covers everything on the page. Shown again as a popover, the box moves above it.
  // Browsers without popovers (before 2024) draw it as an ordinary fixed box.
  useEffect(() => {
    const element = box.current;
    if (!element || !("showPopover" in element)) return;
    element.hidePopover();
    if (count > 0) element.showPopover();
  }, [count]);

  return (
    <div
      ref={box}
      {...{ popover: "manual" }}
      role="status"
      aria-live="polite"
      className="pointer-events-none fixed inset-x-3 bottom-[calc(var(--bottomnav-height)+var(--safe-bottom)+0.75rem)] top-auto z-50 m-0 w-auto flex-col items-center gap-2 overflow-visible border-0 bg-transparent p-0 text-ink [&:popover-open]:flex lg:inset-x-auto lg:bottom-6 lg:right-6 lg:items-end"
    >
      {toasts.map(({ id, tone, text }) => (
        <div
          key={id}
          className="pointer-events-auto flex w-full max-w-sm animate-drawer-in items-center gap-2.5 rounded-sheet border border-rule bg-raised py-1 pl-3.5 pr-1 shadow-float"
        >
          <Icon
            name={tone === "success" ? "check" : "alert"}
            className={cx("size-5", tone === "success" ? "text-success" : "text-danger")}
          />
          <p className="min-w-0 flex-1 py-1.5">{text}</p>
          <IconButton icon="close" label={t("action.close")} onClick={() => dismissToast(id)} />
        </div>
      ))}
    </div>
  );
}
