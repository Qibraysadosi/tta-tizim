import type { ReactNode } from "react";
import { t } from "@/i18n";
import { Button } from "./Button";
import { Dialog } from "./Dialog";

interface ConfirmDialogProps {
  open: boolean;
  onClose: () => void;
  /** The question: "Hisobot o'chirilsinmi?" */
  title: string;
  /** What exactly will happen, by name, and whether it can be put right afterwards. */
  children: ReactNode;
  /** The action itself, not "Ha": "O'chirish". */
  confirm: string;
  onConfirm: () => void;
  busy?: boolean;
}

/** Asked before something that cannot be taken back. The focus starts on the way out, so that Enter harms nothing. */
export function ConfirmDialog({ open, onClose, title, children, confirm, onConfirm, busy }: ConfirmDialogProps) {
  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={title}
      footer={
        <>
          <Button className="flex-1" data-autofocus onClick={onClose}>
            {t("action.cancel")}
          </Button>
          <Button variant="danger" className="flex-1" busy={busy} onClick={onConfirm}>
            {confirm}
          </Button>
        </>
      }
    >
      <div className="px-4 py-4 text-ink-2 sm:px-5">{children}</div>
    </Dialog>
  );
}
