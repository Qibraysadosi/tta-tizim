/** Sums and prices of advertising in words: what is shown when there are several currencies, or nothing to divide by. */
import type { Schema } from "@/api/types";
import { t } from "@/i18n";
import { daysBetween } from "@/lib/dates";
import { formatMoney } from "@/lib/format";

export type Ads = Schema<"Ads">;
type AdCosts = Schema<"AdCosts">;
type AdLeads = Schema<"AdLeads">;

export type Price = "per_keladi" | "per_lead" | "per_voucher";

/**
 * Currencies are never added up. The money of all of them went for the same people, so one person cost "2,43 $" and
 * "3 100 so'm" on top of it: the others are written with a plus.
 */
export function otherCurrencies(costs: readonly AdCosts[], price: Price): string | null {
  const others = costs.slice(1).filter((cost) => cost[price] !== null);
  return others.length > 0 ? others.map((cost) => `+ ${formatMoney(cost[price], cost.currency)}`).join(" ") : null;
}

/** By how many people the money was divided, or why it could not be. */
export function describePeople(leads: AdLeads | null, price: Price): string {
  if (!leads?.leads) return t("ads.no_leads");
  if (price === "per_lead") return t("ads.leads", { count: leads.leads });
  if (price === "per_keladi") {
    if (leads.keladi === null) return t("ads.work_not_loaded");
    return leads.keladi ? t("ads.keladi", { count: leads.keladi }) : t("ads.no_keladi");
  }
  if (leads.found === null) return t("ads.voucher_not_loaded");
  return leads.found ? t("ads.leads", { count: leads.found }) : t("ads.no_voucher");
}

/** How many of those who were found in the voucher system are doubtful; null when all of them are certain. */
export function describeDoubts(leads: AdLeads | null): string | null {
  const doubts = [
    leads?.to_check ? t("ads.to_check", { count: leads.to_check }) : null,
    leads?.several ? t("ads.several", { count: leads.several }) : null,
  ].filter((text) => text !== null);
  return doubts.length > 0 ? doubts.join(", ") : null;
}

/** Change of a price against the previous period, in whole percents: with cents the tenths would be made up. */
export function priceChange(price: string | null | undefined, before: string | null | undefined): number | null {
  if (!price || !before || Number(before) === 0) return null;
  return Math.round((Number(price) / Number(before) - 1) * 100) / 100;
}

/** A week has every weekday once. Shorter periods differ by chance, and the leads of today are hardly worked on yet. */
const COMPARABLE_DAYS = 7;

export const isComparable = ({ period }: Ads): boolean =>
  daysBetween(period.first_day, period.last_day) + 1 >= COMPARABLE_DAYS;

/** Are both the reports and the leads loaded for the whole period? */
export const isCovered = ({ first_day, last_day, gaps }: Schema<"AdSummary">, period: Schema<"Period">): boolean =>
  first_day === period.first_day && last_day === period.last_day && gaps.length === 0;
