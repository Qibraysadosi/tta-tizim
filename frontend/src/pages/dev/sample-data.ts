/** Invented data for the component gallery. Names are made up, phone numbers use the unassigned +998 00 range. */
import type { User } from "@/api/auth";
import type { Meta } from "@/api/meta";
import type { ChartPoint } from "@/components/charts/model";
import type { StatusCounts } from "@/components/ui/StatusStrip";
import { addDays, today, weekday } from "@/lib/dates";
import type { LeadStatus } from "@/lib/statuses";

export const sampleUser: User = {
  id: 1,
  full_name: "Namunaev Botir",
  login: "botir",
  role: "admin",
  operator_id: null,
  permissions: [
    "overview:view",
    "own:view",
    "all:view",
    "phones:view",
    "export",
    "import",
    "settings:manage",
    "users:manage",
    "tokens:manage",
  ],
};

const now = today();
const daysAgo = (count: number) => `${addDays(now, -count)}T04:41:00Z`;
const named = (names: string[]) => names.map((name, index) => ({ id: index + 1, name, is_active: true }));

export const sampleMeta: Meta = {
  organization: { name: "Toshkent ta'lim akademiyasi", short_name: "TTA" },
  courses: named(["Buxgalteriya", "Kompyuter savodxonligi", "Mobilografiya", "Marketing", "Massaj", "Hamshiralik"]),
  districts: [
    ["Chilonzor", "Toshkent shahri"],
    ["Yashnobod", "Toshkent shahri"],
    ["Mirzo Ulug'bek", "Toshkent shahri"],
    ["Olmazor", "Toshkent shahri"],
    ["Sergeli", "Toshkent shahri"],
    ["Uchtepa", "Toshkent shahri"],
    ["Zangiota", "Toshkent viloyati"],
    ["Qibray", "Toshkent viloyati"],
    ["Chirchiq", "Toshkent viloyati"],
    ["Yangiyo'l", "Toshkent viloyati"],
    ["Bo'stonliq", "Toshkent viloyati"],
  ].map(([name = "", region = ""], index) => ({ id: index + 1, name, region, is_active: true })),
  sources: named(["Meta forma", "Instagram bot", "Sayt", "Qo'lda", "Boshqa"]),
  operators: named(["Dilnoza", "Sardor", "Malika", "Jasur"]),
  first_day: addDays(now, -180),
  last_day: now,
  has_work: true,
  freshness: [
    { kind: "telegram", last_import_at: daysAgo(0), data_until: null, as_of: null, is_stale: false, limit_days: 2 },
    { kind: "sheet", last_import_at: daysAgo(2), data_until: null, as_of: null, is_stale: false, limit_days: 7 },
    { kind: "voucher", last_import_at: daysAgo(9), data_until: null, as_of: null, is_stale: true, limit_days: 7 },
    { kind: "attendance", last_import_at: daysAgo(3), data_until: null, as_of: null, is_stale: false, limit_days: 7 },
    { kind: "ads", last_import_at: null, data_until: null, as_of: null, is_stale: true, limit_days: 3 },
  ],
};

/** Two years, the longest period of the API. A wave with a weekly rhythm: Sundays are quiet, one day has no data. */
export const samplePoints: ChartPoint[] = Array.from({ length: 731 }, (_, position) => {
  const index = position - 701;
  const x = addDays(now, index - 29);
  const isSunday = weekday(x) === 6;
  const leads = Math.round((isSunday ? 38 : 96) + 26 * Math.sin(index / 2.7) + (Math.abs(index * 37) % 23));
  const missing = index === 11;
  return {
    x,
    values: {
      leads: missing ? null : leads,
      previous: Math.round(leads * 0.82 + ((index * 13) % 17)),
      keladi: missing ? null : Math.round(leads * 0.27),
      oylayapti: missing ? null : Math.round(leads * 0.14),
      kotarmadi: missing ? null : Math.round(leads * 0.31),
      rad_etdi: missing ? null : Math.round(leads * 0.12),
      raqam_yoq: missing ? null : Math.round(leads * 0.05),
      none: missing ? null : Math.round(leads * (index > 26 ? 0.4 : 0.06)),
    },
  };
});

export const sampleCounts: StatusCounts = {
  keladi: 412,
  oylayapti: 188,
  kotarmadi: 463,
  rad_etdi: 171,
  raqam_yoq: 64,
  none: 97,
};

export interface SampleLead {
  id: number;
  name: string;
  phone: string;
  course: string;
  district: string | null;
  status: LeadStatus;
  operator: string | null;
  receivedAt: string;
  answerSeconds: number | null;
}

const lead = (id: number, row: Omit<SampleLead, "id" | "phone" | "receivedAt">, minutesAgo: number): SampleLead => ({
  id,
  phone: `+99800${String(1_234_567 + id * 8_731).slice(0, 7)}`,
  receivedAt: new Date(Date.parse(`${now}T05:20:00Z`) - minutesAgo * 60_000).toISOString(),
  ...row,
});

export const sampleLeads: SampleLead[] = [
  lead(1, { name: "Karimova Nilufar", course: "Buxgalteriya", district: "Chilonzor", status: "none", operator: null, answerSeconds: null }, 12),
  lead(2, { name: "Tursunov Aziz Baxtiyor o'g'li", course: "Kompyuter savodxonligi", district: "Mirzo Ulug'bek", status: "keladi", operator: "Dilnoza", answerSeconds: 540 }, 95),
  lead(3, { name: "Ғуломова Шаҳло", course: "Hamshiralik", district: "Qibray", status: "oylayapti", operator: "Sardor", answerSeconds: 4_500 }, 190),
  lead(4, { name: "Madina", course: "Massaj", district: null, status: "kotarmadi", operator: "Malika", answerSeconds: 8_100 }, 1_300),
  lead(5, { name: "Raximov Otabek", course: "Mobilografiya", district: "Yangiyo'l", status: "rad_etdi", operator: "Dilnoza", answerSeconds: 95_400 }, 2_900),
  lead(6, { name: "Yo'ldosheva Gulchehra", course: "Marketing", district: "Sergeli", status: "raqam_yoq", operator: null, answerSeconds: 1_260 }, 4_600),
];
