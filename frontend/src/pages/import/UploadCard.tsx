import { type ReactNode, useId } from "react";
import { ApiError, errorText } from "@/api/errors";
import { Button } from "@/components/ui/Button";
import { buttonClass } from "@/components/ui/button-class";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/icons";
import { LeaveDialog } from "@/components/ui/LeaveDialog";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { formatFileSize, formatPercent } from "@/lib/format";
import { showToast } from "@/lib/toast";
import { useDroppedFiles } from "./useDroppedFiles";
import type { Uploading } from "./useUpload";

/** The first card of the page: a place for a file, then how far it has got. */
export function UploadCard({ upload }: { upload: Uploading }) {
  const { state } = upload;
  return (
    <Card title={state.status === "idle" ? t("import.upload.title") : undefined}>
      {state.status === "sending" && <Sending upload={upload} />}
      {state.status === "failed" && <Failed upload={upload} />}
      {state.status === "idle" && <DropZone upload={upload} />}
      <UploadGuard upload={upload} />
    </Card>
  );
}

/** Leaving while the file is on its way would stop it. */
export function UploadGuard({ upload }: { upload: Uploading }) {
  return (
    <LeaveDialog
      blocker={upload.blocker}
      title={t("import.upload.leave_title")}
      text={t("import.upload.leave_text")}
      stay={t("import.upload.stay")}
      leave={t("import.upload.leave")}
    />
  );
}

function DropZone({ upload }: { upload: Uploading }) {
  const choose = (files: FileList) => {
    const [file] = files;
    if (!file) return;
    if (files.length > 1) showToast(t("import.upload.only_first", { name: file.name }));
    void upload.start(file);
  };
  const isDragging = useDroppedFiles(choose);
  return (
    <div
      className={cx(
        "lg:flex lg:min-h-44 lg:flex-col lg:items-center lg:justify-center lg:rounded-control lg:border-2",
        "lg:border-dashed lg:px-6 lg:py-7 lg:text-center",
        isDragging ? "lg:border-accent lg:bg-accent-soft" : "lg:border-rule-strong",
      )}
    >
      {isDragging ? (
        <p className="font-semibold text-accent lg:text-lead">{t("import.upload.drop_now")}</p>
      ) : (
        <>
          <p className="max-w-md text-ink-2">{t("import.upload.text")}</p>
          <div className="mt-4 lg:flex lg:items-center lg:gap-3">
            <FileButton onFiles={choose} className="w-full lg:w-auto">
              {t("import.upload.choose")}
            </FileButton>
            <span className="hidden text-ink-3 lg:inline">{t("import.upload.or_drop")}</span>
          </div>
        </>
      )}
    </div>
  );
}

interface FileButtonProps {
  onFiles: (files: FileList) => void;
  variant?: "primary" | "secondary";
  className?: string;
  children: ReactNode;
}

/**
 * Opens the file picker of the phone or computer. It does not say which types are wanted: some phones grey out
 * a CSV or JSON file when the page asks for them by extension, and the server explains a wrong file anyway.
 */
export function FileButton({ onFiles, variant = "primary", className, children }: FileButtonProps) {
  const id = useId();
  return (
    <div className={cx("relative", className)}>
      <input
        id={id}
        type="file"
        className="peer sr-only"
        onChange={(event) => {
          if (event.target.files?.length) onFiles(event.target.files);
          // The same file may be chosen again after it has been corrected.
          event.target.value = "";
        }}
      />
      <label
        htmlFor={id}
        className={buttonClass(
          variant,
          "w-full cursor-pointer peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent",
        )}
      >
        <Icon name="import" />
        {children}
      </label>
    </div>
  );
}

export function Sending({ upload }: { upload: Uploading }) {
  const { state } = upload;
  if (state.status !== "sending") return null;
  const { file, share } = state;
  const isSent = share >= 1;
  return (
    <div role="status" className="space-y-3 py-1">
      <div>
        <p className="font-semibold [overflow-wrap:anywhere]">{file.name}</p>
        <p className="text-small text-ink-2">
          {isSent
            ? t("import.upload.checking")
            : t("import.upload.sent", { sent: formatFileSize(file.size * share), size: formatFileSize(file.size) })}
        </p>
      </div>
      <ProgressBar share={isSent ? null : share} label={t("import.upload.sending")} />
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <p className="min-w-0 flex-1 text-small text-ink-3">{!isSent && t("import.upload.keep_open")}</p>
        <Button onClick={upload.cancel}>{t("action.cancel")}</Button>
      </div>
    </div>
  );
}

/** The server has looked at the file and does not take it: once more the same file gets the same answer. */
const isRefused = (error: unknown) => error instanceof ApiError && (error.status === 413 || error.status === 422);

function Failed({ upload }: { upload: Uploading }) {
  const { state } = upload;
  if (state.status !== "failed") return null;
  const buttons = isRefused(state.error) ? (
    <>
      <FileButton onFiles={([file]) => file && void upload.start(file)}>{t("import.next.other")}</FileButton>
      <Button onClick={upload.cancel}>{t("action.cancel")}</Button>
    </>
  ) : (
    <>
      <Button variant="primary" icon="retry" onClick={() => void upload.start(state.file, state.options)}>
        {t("action.retry")}
      </Button>
      <Button onClick={upload.cancel}>{t("import.next.other")}</Button>
    </>
  );
  return (
    <div role="alert" className="space-y-3 py-1">
      <div className="flex items-start gap-2.5">
        <Icon name="alert" className="mt-px size-5 text-danger" />
        <div className="min-w-0 space-y-0.5">
          <p className="font-semibold [overflow-wrap:anywhere]">{t("import.upload.failed", { name: state.file.name })}</p>
          <p className="text-ink-2">{errorText(state.error)}</p>
        </div>
      </div>
      <div className="flex flex-wrap gap-2">{buttons}</div>
    </div>
  );
}

/** `share` null: it is going on, but nobody can say how far. */
export function ProgressBar({ share, label }: { share: number | null; label: string }) {
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={share === null ? undefined : Math.round(share * 100)}
      aria-valuetext={share === null ? undefined : formatPercent(share)}
      className="relative h-2.5 overflow-hidden rounded-full bg-sunken ring-1 ring-inset ring-rule"
    >
      <span
        className={cx("absolute inset-y-0 left-0 rounded-full bg-accent transition-[width]", share === null && "animate-pulse")}
        style={{ width: `${(share ?? 1) * 100}%` }}
      />
    </div>
  );
}
