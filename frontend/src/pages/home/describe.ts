/** What the figures and alerts of the home page say in words, and where they lead. */
import type { Schema } from "@/api/types";
import type { BarItem } from "@/components/charts/HorizontalBars";
import type { OpenLink } from "@/hooks/useOpenLink";
import { t, type MessageKey } from "@/i18n";
import { UNKNOWN_ID } from "@/lib/filters";
import { EMPTY, formatDateTime, formatMoney, formatNumber, formatPercent, formatPeriod, moneyParts } from "@/lib/format";

export type Alert = Schema<"Alert">;

/** Moment in the middle of a sentence: "kecha 18:05". */
const inSentence = (iso: string | null) => formatDateTime(iso).toLowerCase();

/** The number that opens the sentence and the rest of it: "27" + "ta o'quvchi imtihonga qo'yilmaydi". */
export function describeAlert({ code, count, params }: Alert): { number: string | null; text: string } {
  const number = code === "import_stale" || code === "backup_stale" ? params.days : count;
  return {
    number: typeof number === "number" ? formatNumber(number) : null,
    text: t(`home.alert.${code}`, {
      ...params,
      // A file that could not even be recognised belongs to no source
      source: t(params.source === undefined ? "home.unknown_file" : (`source.${params.source}` as MessageKey)),
      share: formatPercent(Number(params.share)),
      moment: inSentence(params.as_of === undefined ? null : String(params.as_of)),
    }),
  };
}

const PAGES: Record<Schema<"AlertTarget">, string> = {
  leads: "/lidlar",
  groups: "/guruhlar",
  import: "/import",
  settings: "/sozlamalar/tanilmaganlar", // the only alert that settings can end is about what was not recognised
};

/** What the page has to show so that its list is as long as the number of the alert says. */
const LISTS: Partial<Record<Schema<"AlertCode">, Readonly<Record<string, string>>>> = {
  // Counted over the last 30 days, whatever period the home page shows
  neglected_leads: { period: "30d", neglected: "true" },
  unrecognized_cards: { period: "30d", unrecognized: "true" },
  students_not_admitted: { mark: "not_admitted" },
  students_cannot_reach: { mark: "impossible" },
  students_behind_pace: { mark: "pace" },
};

/** Address of exactly the rows that the alert counts; undefined when no page helps or it is closed to this user. */
export const alertLink = ({ code, target }: Pick<Alert, "code" | "target">, link: OpenLink) =>
  target ? link(PAGES[target], LISTS[code]) : undefined;

/**
 * What one lead cost, what one of those who promised to come cost (the owner's question 5, TZ 1.1), and how much was
 * spent. Only days for which both the report and the leads are loaded are part of it.
 */
export function describeCost(
  { costs, reason, first_day, last_day, gaps }: Schema<"CostTile">,
  period: Schema<"Period">,
): { value: string; unit: string; note: string } {
  const [main, ...others] = costs;
  if (!main) return { value: EMPTY, unit: "", note: reason ? t(`home.cost_${reason}`) : "" };
  const sum = formatMoney(Number(main.spend), main.currency);
  const isWhole = first_day === period.first_day && last_day === period.last_day;
  const notes = [
    main.per_keladi !== null &&
      t("home.per_keladi", { sum: formatMoney(Number(main.per_keladi), main.currency) }),
    isWhole || !first_day || !last_day
      ? t("home.spent", { sum })
      : t("home.spent_on", { days: formatPeriod(first_day, last_day), sum }),
    // The report of these days was never uploaded: neither their money nor their leads are part of the figures
    gaps.length > 0 &&
      t("home.cost_gaps", { days: gaps.map((gap) => formatPeriod(gap.first_day, gap.last_day)).join(", ") }),
    // Currencies are never added up: the others stand beside the first one
    others.length > 0 &&
      t("home.cost_also", {
        sums: others.map(({ value, currency }) => formatMoney(value === null ? null : Number(value), currency)).join(", "),
      }),
  ];
  return {
    ...moneyParts(main.value === null ? null : Number(main.value), main.currency),
    note: notes.filter(Boolean).join(", "),
  };
}

/**
 * Up to when the answers are loaded, when that is earlier than the leads: the history of the group has a file of its
 * own. The figures about answers go only so far. Undefined when both end together.
 */
export function describeAnswers({ as_of, tiles }: Pick<Schema<"Overview">, "as_of" | "tiles">): string | undefined {
  const until = tiles.neglected.as_of;
  return until === null || until === as_of ? undefined : t("home.answers_until", { moment: inSentence(until) });
}

/** Which leads the number is about, and how many others look untouched only because their answers are not loaded. */
export function describeNeglected({ count, unknown }: Schema<"NeglectedTile">, period: string, answers?: string) {
  const about = answers ?? (count === null ? null : t("home.neglected_of", { period }));
  return unknown && count !== null ? `${about}, ${t("home.neglected_unknown", { count: unknown })}` : about;
}

/**
 * The share must not be taken for certain: how many of the found ones are doubtful stands beside it. Who cannot open
 * the list of them (`canCheck` is false) is not told to check them.
 */
export function describeVoucher({ leads, found, to_check, several }: Schema<"CoverageTile">, canCheck: boolean): string {
  if (found === null) return leads === null ? "" : t("home.voucher_not_loaded");
  const doubtful = (to_check ?? 0) + (several ?? 0);
  if (!canCheck && doubtful > 0) return t("home.voucher_doubtful", { found, count: doubtful });
  if (to_check && several) return t("home.voucher_both", { found, to_check, several });
  if (to_check) return t("home.voucher_to_check", { found, to_check });
  return several ? t("home.voucher_several", { found, several }) : t("home.voucher_found", { found });
}

/** "kecha 41 ta", or "kecha shu vaqtgacha 22 ta" while the day is not over; null when it is not known. */
export function describePrevious(
  { previous, previous_until }: Pick<Schema<"CountTile">, "previous" | "previous_until">,
  which: "yesterday" | "week_ago",
): string | null {
  if (previous === null) return null;
  return t(previous_until === null ? `home.${which}` : `home.${which}_so_far`, { count: previous });
}

/** What the change of a figure is compared with, for `StatTile`. */
export const comparedTo = ({ previous_until }: { previous_until: string | null }): string =>
  t(previous_until === null ? "delta.previous_period" : "delta.previous_so_far");

/** So many names are read at a glance; the rest is one line until somebody asks for all. */
export const SHOWN = 5;

/**
 * The largest courses or districts, then what was not recognised, then everything else as one line. `linkTo` gives the
 * list of a group; "everything else" has none.
 */
export function topItems(
  groups: readonly Schema<"FunnelGroup">[],
  by: "course" | "district",
  linkTo: (id: number) => string,
  count = SHOWN,
): BarItem[] {
  const counted = groups.map(({ id, name, stages }) => ({ id, name, leads: stages[0]?.count ?? 0 }));
  const known = counted.filter(({ id }) => id !== null).sort((a, b) => b.leads - a.leads);
  const unknown = counted.find(({ id }) => id === null);
  // A single small group is shown under its own name instead of "everything else"
  const shown = known.length <= count + 1 ? known : known.slice(0, count);
  const others = known.slice(shown.length).reduce((sum, { leads }) => sum + leads, 0);
  return [
    ...shown.map(({ id, name, leads }) => ({ key: id ?? 0, name: name ?? "", value: leads, to: linkTo(id ?? 0) })),
    ...(unknown
      ? [{ key: "unknown", name: t(`filter.unknown.${by}`), value: unknown.leads, to: linkTo(UNKNOWN_ID), isRest: true }]
      : []),
    ...(others > 0 ? [{ key: "others", name: t("home.others"), value: others, isTail: true }] : []),
  ];
}
