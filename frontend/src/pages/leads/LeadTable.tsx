import type { Schema } from "@/api/types";
import { Badge, StatusBadge } from "@/components/ui/Badge";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { PhoneText } from "@/components/ui/PhoneLink";
import { Typed } from "@/components/ui/Typed";
import { useIsTablet, useIsWide } from "@/hooks/useMediaQuery";
import { t } from "@/i18n";
import { EMPTY, formatDateTime } from "@/lib/format";
import { describeEntry, describeWaiting } from "./describe";

type Lead = Schema<"LeadRow">;

/** How the call ended, or for how long nobody has called. */
export function LeadBadge({ lead }: { lead: Lead }) {
  return lead.is_neglected && lead.waiting_sec !== null ? (
    <Badge tone="warn">{describeWaiting(lead.waiting_sec)}</Badge>
  ) : (
    <StatusBadge status={lead.status} />
  );
}

function LeadName({ lead }: { lead: Lead }) {
  if (!lead.full_name) {
    return <span className="line-clamp-2 font-normal text-ink-2">{lead.excerpt ?? t("leads.no_name")}</span>;
  }
  return (
    <>
      {lead.full_name}
      {lead.is_duplicate && <span className="text-small font-normal text-ink-3"> {t("leads.repeated")}</span>}
    </>
  );
}

const NAME: Column<Lead> = { key: "name", header: t("leads.name"), cell: (lead) => <LeadName lead={lead} /> };

const RECEIVED: Column<Lead> = {
  key: "received",
  header: t("leads.received"),
  align: "end",
  cell: (lead) => formatDateTime(lead.received_at),
  phone: "corner",
};

/** A course or a district: its name, or what was typed when nobody knows it. */
const Entry = ({ entry, raw }: { entry: Lead["course"]; raw: string | null }) =>
  entry ? entry.name : <Typed>{describeEntry(entry, raw) ?? EMPTY}</Typed>;

/** On a phone: where the person lives and who has called, on a quiet line of their own. */
const PLACE_AND_OPERATOR: Column<Lead> = {
  key: "place_and_operator",
  header: t("leads.district"),
  cell: ({ district, raw_district: raw, operator }) => {
    const known = [describeEntry(district, raw), operator?.name].filter(Boolean);
    return known.length > 0 ? (
      <span className="block text-small text-ink-3">
        <Typed>{known.join(", ")}</Typed>
      </span>
    ) : null;
  },
  phone: "full",
};

/** What a list is scanned for: name, result, course, time. A narrow card shows no more than this. */
const MAIN = ["name", "status", "course", "received"];

/** Next to the menu, a tablet has room for a little more; who searched by a number wants to see the number. */
const ON_TABLET = { usually: [...MAIN, "operator"], byNumber: ["name", "status", "phone", "received"] };

const leadColumns = (showsPhone: boolean): Column<Lead>[] => [
  NAME,
  {
    key: "status",
    header: t("leads.status"),
    cell: (lead) => <LeadBadge lead={lead} />,
    phone: "aside",
  },
  {
    key: "course",
    header: t("leads.course"),
    cell: (lead) => <Entry entry={lead.course} raw={lead.raw_course} />,
    phone: "line",
  },
  {
    key: "district",
    header: t("leads.district"),
    cell: (lead) => <Entry entry={lead.district} raw={lead.raw_district} />,
    phone: "hidden",
  },
  {
    key: "phone",
    header: t("leads.phone"),
    cell: (lead) => (lead.phone ? <PhoneText number={lead.phone} /> : EMPTY),
    phone: showsPhone ? "line" : "hidden",
  },
  {
    key: "operator",
    header: t("leads.operator"),
    cell: (lead) => lead.operator?.name ?? EMPTY,
    phone: "hidden",
  },
  RECEIVED,
];

/** Cards that could not be read have neither a course nor a result: only their text helps. */
const CARD_COLUMNS: Column<Lead>[] = [
  { ...NAME, header: t("leads.card_text") },
  { key: "source", header: t("leads.source"), cell: (lead) => lead.source.name, phone: "line" },
  RECEIVED,
];

interface LeadTableProps {
  caption: string;
  leads: readonly Lead[];
  linkTo: (lead: Lead) => string;
  /** The list of cards that the panel could not read. */
  isCards?: boolean;
  /** Nobody has touched these leads: a column with their operators would be a column of dashes. */
  isNeglected?: boolean;
  /** Shows the number on a phone too: after a search by number it says why the row is there. */
  showsPhone?: boolean;
  /** The four main columns only, for a narrow card. */
  isShort?: boolean;
}

export function LeadTable({
  caption,
  leads,
  linkTo,
  isCards = false,
  isNeglected = false,
  showsPhone = false,
  isShort = false,
}: LeadTableProps) {
  const isWide = useIsWide();
  const isTablet = useIsTablet();
  const columns = [...leadColumns(showsPhone), ...(isWide || isTablet || isShort ? [] : [PLACE_AND_OPERATOR])];
  const isShown = ({ key }: Column<Lead>) => {
    if (key === "operator" && isNeglected) return false;
    if (isShort) return MAIN.includes(key);
    return !isTablet || ON_TABLET[showsPhone ? "byNumber" : "usually"].includes(key);
  };
  return (
    <DataTable
      caption={caption}
      columns={isCards ? CARD_COLUMNS : columns.filter(isShown)}
      rows={leads}
      rowKey={(lead) => lead.id}
      rowLink={linkTo}
      isCompact={isWide}
    />
  );
}
