import type { ReactNode } from "react";
import { cx } from "@/lib/cx";
import { Icon, type IconName } from "./icons";

export type NoticeTone = "accent" | "success" | "warn" | "danger";

const TONES: Record<NoticeTone, string> = {
  accent: "bg-accent-soft text-accent",
  success: "bg-success-soft text-success",
  warn: "bg-warn-soft text-warn",
  danger: "bg-danger-soft text-danger",
};

const ICONS: Record<NoticeTone, IconName> = { accent: "info", success: "check", warn: "alert", danger: "alert" };

interface NoticeProps {
  tone?: NoticeTone;
  icon?: IconName;
  /** Something is still going on. */
  busy?: boolean;
  title?: string;
  children?: ReactNode;
  /** A button or a link under the text. */
  action?: ReactNode;
  /** "alert" interrupts a screen reader: only for a failure that needs the user. */
  role?: "status" | "alert";
}

/** A strip above the content that has to be read: a question, a warning, something in progress. */
export function Notice({ tone = "accent", icon, busy = false, title, children, action, role }: NoticeProps) {
  return (
    <div
      role={role}
      className={cx("border-y border-rule px-4 py-3 lg:rounded-sheet lg:border lg:px-5", TONES[tone])}
    >
      <div className="flex items-start gap-2.5">
        <Icon name={busy ? "retry" : (icon ?? ICONS[tone])} className={cx("mt-px size-5", busy && "animate-spin")} />
        <div className="min-w-0 flex-1 space-y-1">
          {title && <p className="font-semibold">{title}</p>}
          {children && <div className={cx(title && "text-ink-2")}>{children}</div>}
          {action && <div className="flex flex-wrap gap-2 pt-1.5">{action}</div>}
        </div>
      </div>
    </div>
  );
}
