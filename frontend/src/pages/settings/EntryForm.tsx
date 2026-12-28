import { type ReactNode, useEffect, useRef } from "react";
import { Button } from "@/components/ui/Button";
import { LeaveDialog } from "@/components/ui/LeaveDialog";
import { useLeaveGuard } from "@/hooks/useLeaveGuard";
import { t } from "@/i18n";
import { refusalText } from "./api";

interface EntryFormProps {
  isDirty: boolean;
  isBusy: boolean;
  /** Why the server refused; null when the text already stands beside a field. */
  error: unknown;
  /** Sends the form; `done` closes the window without asking about unsaved changes. */
  onSubmit: (done: () => void) => void;
  onClose: () => void;
  submitLabel?: string;
  children: ReactNode;
}

/** The inside of a window with one entry: fields, and the two buttons that stay in view. */
export function EntryForm({ isDirty, isBusy, error, onSubmit, onClose, submitLabel, children }: EntryFormProps) {
  const guard = useLeaveGuard(isDirty, { withinPage: true });
  const form = useRef<HTMLFormElement>(null);
  /** On a phone the buttons are at hand and the text that was refused may be a screen above them. */
  const showReason = () =>
    requestAnimationFrame(() =>
      form.current?.querySelector("[role=alert], [aria-invalid=true]")?.scrollIntoView({ block: "center" }),
    );
  const wasBusy = useRef(isBusy);
  useEffect(() => {
    if (wasBusy.current && !isBusy) showReason();
    wasBusy.current = isBusy;
  }, [isBusy]);
  return (
    <form
      ref={form}
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        // The window is drawn elsewhere in the page, but its events still pass the form around it, if there is one.
        event.stopPropagation();
        onSubmit(() => {
          guard.release();
          onClose();
        });
        showReason();
      }}
    >
      <div className="space-y-5 px-4 py-4 sm:px-5">
        {error !== null && error !== undefined && (
          <p role="alert" className="rounded-control bg-danger-soft px-3 py-2.5 text-danger">
            {refusalText(error)}
          </p>
        )}
        {children}
      </div>
      <div className="sticky bottom-0 flex gap-2.5 border-t border-rule bg-raised px-4 pb-[calc(0.75rem+var(--safe-bottom))] pt-3 sm:px-5">
        <Button className="flex-1" onClick={onClose}>
          {t("action.cancel")}
        </Button>
        <Button type="submit" variant="primary" className="flex-1" busy={isBusy}>
          {submitLabel ?? t("action.save")}
        </Button>
      </div>
      <LeaveDialog
        blocker={guard.blocker}
        title={t("settings.leave")}
        text={t("settings.leave.text")}
        stay={t("settings.leave.stay")}
        leave={t("settings.leave.go")}
      />
    </form>
  );
}
