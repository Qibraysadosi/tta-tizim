/**
 * What an import has done, in sentences. The numbers come from `summary` of the API; its keys and their meaning are
 * listed in docs/IMPORT.md and docs/IMPORT-TELEGRAM.md, and codes.test.ts checks that each has a text here.
 */
import type { ImportKind } from "@/api/meta";
import { hasMessage, t, tn, type MessageKey } from "@/i18n";
import { isDay } from "@/lib/dates";
import { formatMoney, formatPeriod } from "@/lib/format";

export interface Fact {
  key: string;
  text: string;
  /** Something the owner should look at; a page where it can be put right may be named with it. */
  isWarning?: boolean;
  fix?: { to: string; label: string };
}

type Summary = Readonly<Record<string, unknown>>;

const count = (value: unknown): number => (typeof value === "number" && Number.isFinite(value) ? value : 0);
const names = (value: unknown): string[] => (Array.isArray(value) ? value.filter((item) => typeof item === "string") : []);
const record = (value: unknown): Summary =>
  typeof value === "object" && value !== null && !Array.isArray(value) ? (value as Summary) : {};
/** A CSV file is one sheet without a name. */
const quoted = (texts: readonly string[]) =>
  texts
    .filter(Boolean)
    .map((text) => `«${text}»`)
    .join(", ");

const UNRECOGNIZED = "/sozlamalar/tanilmaganlar";

/** Sentences for one kind may differ: "12 kishi" in a list, "12 nafar o'quvchi" in attendance. */
const textKey = (key: string, kind: ImportKind): MessageKey => {
  const own = `import.fact.${key}.${kind}`;
  return hasMessage(own) ? own : (`import.fact.${key}` as MessageKey);
};

type Reader = (summary: Summary, kind: ImportKind) => Fact | null;

const plain =
  (key: string, extra: Omit<Fact, "key" | "text"> = {}): Reader =>
  (summary, kind) => {
    const number = count(summary[key]);
    return number > 0 ? { key, text: tn(textKey(key, kind), number), ...extra } : null;
  };

const list =
  (key: string, extra: Omit<Fact, "key" | "text"> = {}): Reader =>
  (summary) => {
    const text = quoted(names(summary[key]));
    return text ? { key, text: t(`import.fact.${key}` as MessageKey, { names: text }), ...extra } : null;
  };

const courses = { to: `${UNRECOGNIZED}?tur=kurslar`, label: t("import.fix.courses") };
const districts = { to: `${UNRECOGNIZED}?tur=tumanlar`, label: t("import.fix.districts") };

const ours: Reader = ({ ours: number }) => {
  if (number === undefined) return null;
  return count(number) > 0
    ? { key: "ours", text: tn("import.fact.ours", count(number)) }
    : {
        key: "ours",
        text: t("import.fact.ours_none"),
        isWarning: true,
        fix: { to: "/sozlamalar/markaz", label: t("import.fix.names") },
      };
};

const allOurs: Reader = ({ all_ours: isAll }) =>
  isAll === true ? { key: "all_ours", text: t("import.fact.all_ours"), isWarning: true } : null;

/** "Lidlar: 12 ta yangi, 3 ta o'zgargan." Counters that are zero are not worth a word. */
const counters =
  (key: string, ...parts: readonly string[]): Reader =>
  (summary) => {
    const numbers = record(summary[key]);
    const said = parts
      .filter((part) => count(numbers[part]) > 0)
      .map((part) => tn(`import.counter.${part}` as MessageKey, count(numbers[part])));
    return said.length > 0 ? { key, text: t(`import.fact.${key}` as MessageKey, { counters: said.join(", ") }) } : null;
  };

const cards: Reader = ({ cards: value }) => {
  const { unrecognized, partial } = record(value);
  const missed = count(unrecognized);
  const said = [
    missed > 0 && tn("import.fact.cards", missed),
    count(partial) > 0 && tn("import.fact.cards_partial", count(partial)),
  ].filter(Boolean);
  if (said.length === 0) return null;
  return {
    key: "cards",
    text: said.join(" "),
    ...(missed > 0 && {
      isWarning: true,
      fix: { to: "/lidlar?unrecognized=true&period=90d", label: t("import.fix.cards") },
    }),
  };
};

const unknownEmoji: Reader = ({ unknown_emoji: value }) => {
  const found = Object.entries(record(value)).filter(([, number]) => count(number) > 0);
  if (found.length === 0) return null;
  const shown = found.map(
    ([emoji, number]) => `${emoji === "custom" ? t("import.fact.custom_emoji") : emoji} ×${count(number)}`,
  );
  return {
    key: "unknown_emoji",
    text: t("import.fact.unknown_emoji", { names: shown.join(", ") }),
    isWarning: true,
    fix: { to: "/sozlamalar/reaksiyalar", label: t("import.fix.emoji") },
  };
};

const skipped: Reader = ({ skipped: value }) => {
  const reasons = Object.entries(record(value))
    .filter(([, number]) => count(number) > 0)
    .map(([reason, number]) => {
      const key = `import.skipped.${reason}`;
      return hasMessage(key) ? tn(key, count(number)) : `${reason} ${count(number)}`;
    });
  return reasons.length > 0
    ? { key: "skipped", text: t("import.fact.skipped", { reasons: reasons.join(", ") }) }
    : null;
};

const chatsOf = (value: unknown): Summary[] => (Array.isArray(value) ? value : []).map(record);
const title = ({ name }: Summary) => (typeof name === "string" && name ? name : "—");

const chats: Reader = ({ chats: value }) => {
  const read = chatsOf(value).map((chat) => t("import.fact.chat", { name: title(chat), count: count(chat.messages) }));
  return read.length > 0 ? { key: "chats", text: t("import.fact.chats", { names: read.join(", ") }) } : null;
};

/** An export from before the newest one: it only fills gaps, which explains why so little has changed. */
const olderChats: Reader = ({ chats: value }) => {
  const read = chatsOf(value);
  const older = read.filter((chat) => chat.is_older === true);
  if (older.length === 0) return null;
  const text =
    older.length === read.length
      ? t("import.fact.older")
      : t("import.fact.older_some", { names: quoted(older.map(title)) });
  return { key: "older_chats", text, isWarning: true };
};

const unknownStatuses: Reader = ({ unknown_statuses: number, unknown_status_texts: texts }) => {
  if (count(number) === 0) return null;
  const listed = quoted(names(texts));
  const sentence = tn("import.fact.unknown_statuses", count(number));
  return {
    key: "unknown_statuses",
    text: listed ? `${sentence} ${t("import.fact.unknown_status_texts", { names: listed })}` : sentence,
    isWarning: true,
  };
};

const period: Reader = ({ first_day: first, last_day: last }) =>
  typeof first === "string" && typeof last === "string" && isDay(first) && isDay(last)
    ? { key: "period", text: t("import.fact.period", { period: formatPeriod(first, last) }) }
    : null;

/** Sums of money are texts in JSON: { USD: "152.30" }. The key is empty when the file does not tell the currency. */
const spend: Reader = ({ spend: value }) => {
  const sums = Object.entries(record(value))
    .filter(([, amount]) => typeof amount === "string")
    .map(([currency, amount]) => {
      const sum = formatMoney(amount as string, currency);
      return currency ? sum : t("import.fact.spend_no_currency", { sum });
    });
  return sums.length > 0 ? { key: "spend", text: t("import.fact.spend", { sums: sums.join(", ") }) } : null;
};

/** Names of campaigns are long, and there may be fifty of them. */
const SHOWN_CAMPAIGNS = 5;

/** No warning: a campaign may well be about all courses. */
const campaigns: Reader = ({ campaigns_without_course: value }) => {
  const all = names(value);
  if (all.length === 0) return null;
  const rest = all.length - SHOWN_CAMPAIGNS;
  const shown = [quoted(all.slice(0, SHOWN_CAMPAIGNS)), ...(rest > 0 ? [tn("import.fact.more_names", rest)] : [])];
  return {
    key: "campaigns",
    text: t("import.fact.campaigns_without_course", { names: shown.join(", ") }),
    fix: { to: "/sozlamalar/kurslar", label: t("import.fix.campaigns") },
  };
};

const SHEETS = [list("sheets"), list("skipped_sheets", { isWarning: true })];

/** Problems first, then what changed, then where it came from. */
const READERS: Record<ImportKind, readonly Reader[]> = {
  telegram: [
    counters("leads", "new", "updated"),
    counters("comments", "new", "updated"),
    counters("reactions", "added", "removed"),
    cards,
    unknownEmoji,
    olderChats,
    skipped,
    chats,
  ],
  sheet: [
    plain("unknown_courses", { isWarning: true, fix: courses }),
    plain("invalid_phones"),
    plain("repeated_rows"),
    plain("left_out"),
    ...SHEETS,
  ],
  voucher: [
    ours,
    allOurs,
    unknownStatuses,
    plain("unknown_courses", { isWarning: true, fix: courses }),
    plain("unknown_districts", { isWarning: true, fix: districts }),
    plain("new_groups"),
    plain("joined"),
    plain("left_out"),
    plain("left_out_with_hours", { isWarning: true }),
    plain("invalid_phones"),
    plain("invalid_dates"),
    plain("unused_numbers"),
    plain("repeated_rows"),
    ...SHEETS,
  ],
  attendance: [
    plain("groups"),
    plain("students"),
    plain("new_groups"),
    plain("new_students"),
    plain("days_new"),
    plain("days_updated"),
    plain("days_removed"),
    plain("unknown_courses", { isWarning: true, fix: courses }),
    plain("not_in_list"),
    plain("left_out"),
    ...SHEETS,
  ],
  ads: [
    spend,
    period,
    campaigns,
    plain("replaced_rows"),
    plain("merged_rows"),
    plain("sum_rows"),
    ...SHEETS,
  ],
};

/** Keys of `summary` that have a sentence of their own; the test compares them with the documentation. */
export const FACT_KEYS: Record<ImportKind, readonly string[]> = {
  telegram: ["leads", "comments", "cards", "reactions", "unknown_emoji", "skipped", "chats"],
  sheet: ["sheets", "skipped_sheets", "repeated_rows", "invalid_phones", "unknown_courses", "left_out"],
  voucher: [
    "sheets",
    "skipped_sheets",
    "repeated_rows",
    "invalid_phones",
    "left_out",
    "left_out_with_hours",
    "ours",
    "all_ours",
    "joined",
    "new_groups",
    "unused_numbers",
    "invalid_dates",
    "unknown_courses",
    "unknown_districts",
    "unknown_statuses",
    "unknown_status_texts",
  ],
  attendance: [
    "sheets",
    "skipped_sheets",
    "groups",
    "new_groups",
    "unknown_courses",
    "students",
    "new_students",
    "not_in_list",
    "days_new",
    "days_updated",
    "days_removed",
    "left_out",
  ],
  ads: [
    "sheets",
    "skipped_sheets",
    "first_day",
    "last_day",
    "spend",
    "sum_rows",
    "merged_rows",
    "replaced_rows",
    "campaigns_without_course",
  ],
};

export const describeResult = (kind: ImportKind, summary: Summary): Fact[] =>
  READERS[kind].flatMap((reader) => reader(summary, kind) ?? []);
