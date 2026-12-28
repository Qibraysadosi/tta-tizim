/** Invented leads for the tests. The day is 22 December 2026, 09:41 in Tashkent; phone numbers are of the unassigned range. */
import type { Schema } from "@/api/types";

type Lead = Schema<"LeadRow">;
type LeadEvent = Schema<"LeadEventOut">;
type LeadDetail = Schema<"LeadDetail">;

export const NOW = new Date("2026-12-22T04:41:00Z");

const aziza = { id: 1, name: "Aziza" };

export const lead = (change: Partial<Lead> = {}): Lead => ({
  id: 7,
  received_at: "2026-12-21T12:05:00Z",
  full_name: "Karimova Nilufar",
  excerpt: null,
  phone: "+998001234567",
  age: 24,
  is_eligible: true,
  course: { id: 3, name: "Massaj" },
  raw_course: "massaj kursi",
  district: { id: 2, name: "Chilonzor", region: "Toshkent shahri" },
  raw_district: "chilonzor",
  source: { id: 1, name: "Meta forma" },
  status: "keladi",
  operator: aziza,
  comments: 1,
  is_processed: true,
  is_neglected: false,
  waiting_sec: null,
  is_duplicate: false,
  in_voucher: true,
  to_check: false,
  ...change,
});

export const meta: Schema<"Meta"> = {
  organization: null,
  courses: [{ id: 3, name: "Massaj", is_active: true }],
  districts: [],
  sources: [],
  operators: [{ id: 1, name: "Aziza", is_active: true }],
  first_day: "2026-06-01",
  last_day: "2026-12-22",
  has_work: true,
  freshness: [],
};

/** Nobody has called for five and a half working hours. */
export const neglected = lead({
  id: 8,
  full_name: "Tursunov Aziz",
  status: null,
  operator: null,
  comments: 0,
  is_processed: false,
  is_neglected: true,
  waiting_sec: 19_800,
});

export const leadPage = (items: Lead[], total = items.length): Schema<"LeadPage"> => ({
  items,
  total,
  page: 1,
  page_size: 30,
  as_of: "2026-12-22T04:30:00Z",
  unknown: 0,
});

export const event = (change: Partial<LeadEvent> = {}): LeadEvent => ({
  id: 1,
  kind: "reaction",
  at: "2026-12-22T04:12:00Z",
  is_time_estimated: false,
  status: "keladi",
  emoji: "👍",
  text: null,
  operator: aziza,
  is_operator_inferred: false,
  author: null,
  removed_at: null,
  is_counted: true,
  ...change,
});

export const detail = (change: Partial<LeadDetail> = {}): LeadDetail => ({
  lead: lead(),
  raw_text: "Ism: Karimova Nilufar\nTelefon raqami: 00 123 45 67\nkurs: massaj kursi",
  parse_state: "ok",
  phones: [{ number: "+998001234567", is_primary: true, is_valid: true }],
  extra_courses: [],
  status_at: "2026-12-22T04:12:00Z",
  responder: aziza,
  first_response_at: "2026-12-22T04:12:00Z",
  first_response_sec: 58_020,
  first_response_work_sec: 4_020,
  events: [event(), event({ id: 2, kind: "comment", status: null, emoji: null, text: "ertaga keladi" })],
  is_work_known: true,
  other_applications: [],
  rules: { added_since: "2026-08-01", voucher_since: "2026-07-15", q3_enabled: true, q3_only_incomplete: false },
  match: {
    is_found: false,
    to_check: false,
    rule: null,
    flags: [],
    similarity: 0.6,
    others: null,
    has_same_phone: null,
    reason: "not_listed",
    citizen: null,
  },
  ...change,
});
