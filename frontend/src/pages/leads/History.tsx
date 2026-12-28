import type { ReactNode } from "react";
import type { Schema } from "@/api/types";
import { StatusBadge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { STATUS_MARK, toLeadStatus } from "@/lib/statuses";
import { describeFirstResponse, describeMoment, groupEvents } from "./describe";

type LeadEvent = Schema<"LeadEventOut">;

/** What happened to the lead, from its arrival on: reactions with the colour of their status, comments as written. */
export function History({ detail }: { detail: Schema<"LeadDetail"> }) {
  const { lead, events, is_work_known: isKnown } = detail;
  return (
    <Card title={t("leads.history")} note={describeFirstResponse(detail)}>
      <ol>
        <Step colour="var(--accent)" meta={`${lead.source.name}, ${describeMoment(lead.received_at)}`}>
          <p className="font-medium">{t("leads.arrived")}</p>
        </Step>
        {groupEvents(events).map((moment) => (
          <Step key={moment.events[0]?.id} colour={colourOf(moment.events)} meta={moment.meta}>
            {moment.events.map((event) => (
              <EventContent key={event.id} event={event} />
            ))}
          </Step>
        ))}
        {events.length === 0 && (
          <Step>
            <p className="text-ink-2">{t(isKnown ? "leads.untouched" : "leads.answers_not_loaded")}</p>
          </Step>
        )}
      </ol>
    </Card>
  );
}

const colourOf = (events: readonly LeadEvent[]) => {
  const reaction = events.filter(({ kind }) => kind === "reaction").at(-1);
  return reaction && STATUS_MARK[toLeadStatus(reaction.status)];
};

function EventContent({ event }: { event: LeadEvent }) {
  if (event.kind === "comment") {
    return <p className="whitespace-pre-wrap">{event.text ?? t("leads.comment_without_text")}</p>;
  }
  if (event.status === null) return <p>{t("leads.odd_reaction", { emoji: event.emoji ?? "" })}</p>;
  return (
    <p className={cx("mb-0.5", event.removed_at && "line-through opacity-60")}>
      <StatusBadge status={event.status} />
    </p>
  );
}

interface StepProps {
  /** Colour of the mark; without a reaction it is hollow. */
  colour?: string;
  meta?: string;
  children: ReactNode;
}

function Step({ colour, meta, children }: StepProps) {
  return (
    <li className="group relative pb-4 pl-6 last:pb-0">
      <span className="absolute -bottom-2 left-[5px] top-2 w-px bg-rule group-last:hidden" />
      <span
        className={cx("absolute left-0 top-1.5 size-[11px] rounded-full", !colour && "border-2 border-rule-strong bg-sheet")}
        style={colour ? { backgroundColor: colour } : undefined}
      />
      {children}
      {meta && <p className="text-small text-ink-3">{meta}</p>}
    </li>
  );
}
