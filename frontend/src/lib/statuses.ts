/** Results of a call (TZ 2.2), from best to worst; `none` is a lead that nobody has marked yet. */
export const LEAD_STATUSES = ["keladi", "oylayapti", "kotarmadi", "rad_etdi", "raqam_yoq", "none"] as const;

export type LeadStatus = (typeof LEAD_STATUSES)[number];

/** The API sends null when a lead has no status. An unknown code is shown as "no status" too. */
export function toLeadStatus(code: string | null | undefined): LeadStatus {
  return LEAD_STATUSES.find((status) => status === code) ?? "none";
}

/** Colour for bars and dots. */
export const STATUS_MARK: Record<LeadStatus, string> = {
  keladi: "var(--keladi)",
  oylayapti: "var(--oylayapti)",
  kotarmadi: "var(--kotarmadi)",
  rad_etdi: "var(--rad-etdi)",
  raqam_yoq: "var(--raqam-yoq)",
  none: "var(--holatsiz)",
};
