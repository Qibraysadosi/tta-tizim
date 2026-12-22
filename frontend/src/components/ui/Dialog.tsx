import { type ReactNode, useEffect, useId, useReducer, useRef } from "react";
import { createPortal } from "react-dom";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { IconButton } from "./IconButton";

interface DialogProps {
  open: boolean;
  onClose: () => void;
  title: string;
  /** Buttons that stay in view while the content scrolls. */
  footer?: ReactNode;
  children: ReactNode;
}

/**
 * Modal window: a sheet at the bottom of a phone, within reach of the thumb, and a centred window elsewhere.
 *
 * Built on `<dialog>`, so the browser itself keeps the focus inside, closes on Esc and gives the focus back.
 * The content is mounted only while the window is open: its state starts afresh every time.
 * An element with `data-autofocus` gets the focus first.
 *
 * Drawn directly in <body>: inside a menu that is hidden at another width, an open window would vanish when a tablet
 * is turned, but still block the page.
 */
export function Dialog({ open, onClose, title, footer, children }: DialogProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [, checkAgain] = useReducer((count: number) => count + 1, 0);

  // After every render, not only when `open` changes: a window that must not close yet (unsaved text) comes back.
  useEffect(() => {
    const element = dialog.current;
    if (!element || element.open === open) return;
    if (open) {
      element.showModal();
      element.querySelector<HTMLElement>("[data-autofocus]")?.focus();
    } else {
      element.close();
    }
  });

  return createPortal(
    <dialog
      ref={dialog}
      aria-labelledby={titleId}
      // React passes these two events on from a window opened inside this one (a question about unsaved text).
      onClose={(event) => {
        if (event.target !== event.currentTarget || !open) return;
        // The browser has closed the window itself. If it must not close yet, the next render shows it again.
        onClose();
        checkAgain();
      }}
      onCancel={(event) => {
        if (event.target !== event.currentTarget) return;
        // Esc only asks, like a tap beside the window; whether it closes is decided by `open`.
        event.preventDefault();
        onClose();
      }}
      onMouseDown={(event) => {
        // The window itself is covered by its content, so only the area around it is hit directly.
        if (event.target === event.currentTarget) onClose();
      }}
      className={cx(
        "mx-0 mb-0 mt-auto max-h-[88vh] w-full max-w-none overflow-hidden rounded-t-drawer bg-raised p-0 text-ink shadow-float",
        "backdrop:bg-scrim backdrop:animate-fade-in open:flex open:animate-drawer-in sm:m-auto sm:w-[30rem] sm:rounded-sheet",
      )}
    >
      {open && (
        <div className="flex min-h-0 w-full flex-col">
          <header className="flex items-center gap-2 border-b border-rule py-1.5 pl-4 pr-1.5 sm:pl-5">
            <h2 id={titleId} className="min-w-0 flex-1 text-lead font-semibold">
              {title}
            </h2>
            <IconButton icon="close" label={t("action.close")} onClick={onClose} />
          </header>
          <div className={cx("min-h-0 flex-1 overflow-y-auto overscroll-contain", !footer && "pb-safe-bottom")}>
            {children}
          </div>
          {footer && (
            <footer className="flex gap-2 border-t border-rule px-4 pb-[calc(0.75rem+var(--safe-bottom))] pt-3 sm:px-5">
              {footer}
            </footer>
          )}
        </div>
      )}
    </dialog>,
    document.body,
  );
}
