import { type ReactNode, useState } from "react";
import { Button } from "@/components/ui/Button";
import { CopyButton } from "@/components/ui/CopyButton";
import { LeaveDialog } from "@/components/ui/LeaveDialog";
import { useLeaveGuard } from "@/hooks/useLeaveGuard";
import { t } from "@/i18n";

interface ShownOnceProps {
  title: string;
  children: ReactNode;
  /** What stands above the secret, such as the login that belongs to a password. */
  above?: { label: string; value: string };
  secret: { label: string; value: string };
  /** What the button copies: the secret, or a whole message to send. */
  copy: string;
  /** Advice under the buttons' own line: where the secret belongs. */
  note?: ReactNode;
  /** The question when the window is closed before anything was copied. */
  question: string;
  onClose: () => void;
}

/** Only a page that came over https has a clipboard. */
const hasClipboard = () => (navigator.clipboard as Clipboard | undefined) !== undefined;

/** A new password or token. The server keeps only a digest of it, so this window is the one chance to take it. */
export function ShownOnce({ title, children, above, secret, copy, note, question, onClose }: ShownOnceProps) {
  const [isTaken, setTaken] = useState(false);
  // A tap beside the window would throw it away, and so would the button under it.
  const guard = useLeaveGuard(!isTaken, { withinPage: true });
  return (
    <div className="space-y-4 px-4 py-4 sm:px-5" onCopy={() => setTaken(true)}>
      <div className="space-y-1">
        <h3 className="text-lead font-semibold">{title}</h3>
        <p className="text-ink-2">{children}</p>
      </div>
      <dl className="space-y-2 rounded-control border border-rule-strong px-3.5 py-3">
        {above && (
          <div>
            <dt className="text-small text-ink-3">{above.label}</dt>
            <dd className="select-all font-semibold [overflow-wrap:anywhere]">{above.value}</dd>
          </div>
        )}
        <div>
          <dt className="text-small text-ink-3">{secret.label}</dt>
          <dd className="select-all text-title font-semibold tracking-wide [overflow-wrap:anywhere]">{secret.value}</dd>
        </div>
      </dl>
      {note && <p className="text-small text-ink-2">{note}</p>}
      {!hasClipboard() && <p className="text-small text-ink-2">{t("settings.once.by_hand")}</p>}
      <div className="flex flex-wrap gap-2.5 pb-2">
        {hasClipboard() && (
          <CopyButton text={copy} label={t("settings.once.copy")} onCopied={() => setTaken(true)} />
        )}
        <Button variant="primary" className="flex-1" onClick={onClose}>
          {t("settings.once.done")}
        </Button>
      </div>
      <LeaveDialog
        blocker={guard.blocker}
        title={question}
        text={t("settings.once.leave.text")}
        stay={t("settings.once.leave.stay")}
        leave={t("action.close")}
      />
    </div>
  );
}
