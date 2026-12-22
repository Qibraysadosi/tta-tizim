import type { ReactNode } from "react";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { toLeadStatus, type LeadStatus } from "@/lib/statuses";
import { Icon } from "./icons";

const BADGE = "inline-flex items-center gap-1 whitespace-nowrap rounded-badge px-1.5 py-0.5 text-small font-medium";

type Tone = "neutral" | "accent" | "success" | "warn" | "danger";

const TONES: Record<Tone, string> = {
  neutral: "bg-holatsiz-soft text-holatsiz-text",
  accent: "bg-accent-soft text-accent",
  success: "bg-success-soft text-success",
  warn: "bg-warn-soft text-warn",
  danger: "bg-danger-soft text-danger",
};

export function Badge({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return <span className={cx(BADGE, TONES[tone])}>{children}</span>;
}

const STATUS_TONES: Record<LeadStatus, string> = {
  keladi: "bg-keladi-soft text-keladi-text",
  oylayapti: "bg-oylayapti-soft text-oylayapti-text",
  kotarmadi: "bg-kotarmadi-soft text-kotarmadi-text",
  rad_etdi: "bg-rad-etdi-soft text-rad-etdi-text",
  raqam_yoq: "bg-raqam-yoq-soft text-raqam-yoq-text",
  none: "bg-holatsiz-soft text-holatsiz-text",
};

/** Result of a call. The glyph and the word say it, the colour only helps to find it in a list. */
export function StatusBadge({ status: code }: { status: string | null | undefined }) {
  const status = toLeadStatus(code);
  return (
    <span className={cx(BADGE, STATUS_TONES[status])}>
      <Icon name={`status-${status}`} className="size-3.5" strokeWidth={2.75} />
      {t(`status.${status}`)}
    </span>
  );
}
