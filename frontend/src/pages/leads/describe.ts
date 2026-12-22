/** How the facts of a lead are put into words, the same in the list and on the card. */
import type { Schema } from "@/api/types";
import { t } from "@/i18n";
import { formatDateTime, formatDuration, formatWorkTime } from "@/lib/format";

const HOUR = 3600;

/** "5 ish soati javobsiz". The hours are named working hours: "Kecha 17:00" and "2 soat" would contradict each other. */
export function describeWaiting(seconds: number): string {
  return seconds < HOUR
    ? t("leads.waiting", { time: formatDuration(seconds) })
    : t("leads.waiting_hours", { count: Math.floor(seconds / HOUR) });
}

/** Name from the dictionary, otherwise what was written on the card; null when nothing was. */
export function describeEntry(entry: Schema<"Named"> | null, raw: string | null): string | null {
  return entry?.name ?? (raw ? t("leads.not_recognized", { text: raw }) : null);
}

/** Moment in the middle of a line: "Aziza, kecha 18:05". */
export const describeMoment = (iso: string | null) => formatDateTime(iso).toLowerCase();

/** How long the person waited, and how much of it the call centre was open; null as long as nobody has answered. */
export function describeFirstResponse(lead: Schema<"LeadDetail">): string | null {
  const { first_response_sec: all, first_response_work_sec: work } = lead;
  if (all === null) return null;
  const time = formatDuration(all);
  return work === null || work === all
    ? t("leads.first_response", { time })
    : t("leads.first_response_work", { time, work: formatWorkTime(work) });
}

type LeadEvent = Schema<"LeadEventOut">;

/** Who, when, and what is not certain about it. */
export function describeEvent(event: LeadEvent): string {
  return [
    event.operator?.name ?? event.author ?? t("leads.somebody"),
    event.is_operator_inferred && t("leads.operator_guessed"),
    event.is_time_estimated ? t("leads.time_unknown") : describeMoment(event.at),
    event.removed_at && t("leads.removed", { moment: describeMoment(event.removed_at) }),
    !event.is_counted && t("leads.not_counted"),
  ]
    .filter(Boolean)
    .join(", ");
}

/** A reaction and the comment written with it are one thing for the reader: what follows with the same "who, when". */
export function groupEvents(events: readonly LeadEvent[]): { meta: string; events: LeadEvent[] }[] {
  const moments: { meta: string; events: LeadEvent[] }[] = [];
  for (const event of events) {
    const meta = describeEvent(event);
    const last = moments.at(-1);
    if (last?.meta === meta) last.events.push(event);
    else moments.push({ meta, events: [event] });
  }
  return moments;
}
