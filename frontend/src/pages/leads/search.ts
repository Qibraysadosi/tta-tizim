/** What the list of leads is asked for besides the common filters, and its form in the address bar. */
import type { Schema } from "@/api/types";
import { pageNumber, type ParamPatch } from "@/hooks/usePageParams";
import { LEAD_STATUSES, type LeadStatus } from "@/lib/statuses";

/** Lists that are not about the result of a call. */
const MARKS = ["neglected", "duplicates", "unrecognized"] as const;

export type LeadChip = LeadStatus | (typeof MARKS)[number];

/** In the order of the chips: first what needs attention, then the results of the calls, then the odd ones. */
export const LEAD_CHIPS: readonly LeadChip[] = ["neglected", ...LEAD_STATUSES, "duplicates", "unrecognized"];

/** The API takes no longer texts. */
const LONGEST_TEXT = 100;

export interface LeadSearch {
  text: string;
  chips: LeadChip[];
  /** The period means the days on which somebody worked on the leads, not the days they arrived. */
  isByWork: boolean;
  page: number;
}

export function readSearch(params: URLSearchParams): LeadSearch {
  const statuses = params.getAll("status");
  return {
    text: (params.get("q") ?? "").trim().slice(0, LONGEST_TEXT),
    chips: LEAD_CHIPS.filter((chip) => statuses.includes(chip) || (isMark(chip) && params.get(chip) === "true")),
    isByWork: params.get("by") === "work",
    page: pageNumber(params),
  };
}

const isMark = (chip: LeadChip): chip is (typeof MARKS)[number] => MARKS.some((mark) => mark === chip);

const statusesOf = (chips: readonly LeadChip[]): LeadStatus[] =>
  chips.filter((chip): chip is LeadStatus => !isMark(chip));

/** The chips as parameters, for the address and for the API alike. */
export const chipParams = (chips: readonly LeadChip[]): ParamPatch => ({
  status: statusesOf(chips),
  ...Object.fromEntries(MARKS.map((mark) => [mark, chips.includes(mark) ? "true" : null])),
});

/** The same search as part of an order for a document, so that the file has the leads of the screen. */
export const searchOrder = ({ text, chips, isByWork }: LeadSearch) =>
  ({
    status: statusesOf(chips),
    neglected: chips.includes("neglected") || null,
    duplicates: chips.includes("duplicates") || null,
    unrecognized: chips.includes("unrecognized"),
    by: isByWork ? "work" : "arrival",
    q: text,
  }) satisfies Partial<Schema<"LeadsReportIn">>;
