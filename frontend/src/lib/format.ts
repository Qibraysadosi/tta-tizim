/**
 * How numbers, money, time and phones look in the panel (TZ 4.15).
 *
 * Every function accepts `null` ("cannot be calculated", TZ 4.7) and then returns "—", never zero.
 */
import { type MessageKey, t, tn } from "@/i18n";
import { addDays, type Day, isDay, today, toTashkent, weekday } from "./dates";
import { groupDigits, NBSP } from "./digits";

export const EMPTY = "—";

type Maybe<T> = T | null | undefined;

const isNumber = (value: Maybe<number>): value is number => typeof value === "number" && Number.isFinite(value);

/** 12345 -> "12 345" */
export function formatNumber(value: Maybe<number>, maxFraction = 0): string {
  return isNumber(value) ? groupDigits(value, maxFraction) : EMPTY;
}

/** Short form for chart axes and very long sums: 12400 -> "12,4 ming". Up to 9 999 stays in full. */
export function formatCompact(value: Maybe<number>): string {
  if (!isNumber(value)) return EMPTY;
  const size = Math.abs(value);
  if (size >= 999_500_000) return `${groupDigits(value / 1e9, 1)}${NBSP}${t("unit.billion")}`;
  if (size >= 999_500) return `${groupDigits(value / 1e6, 1)}${NBSP}${t("unit.million")}`;
  if (size >= 10_000) return `${groupDigits(value / 1e3, 1)}${NBSP}${t("unit.thousand")}`;
  return groupDigits(value, size < 10 ? 1 : 0);
}

/**
 * Share as a percentage: 0.375 -> "37,5%".
 *
 * Rounding never hides the exception a manager looks for: 1 lead of 3 000 without an answer is "99,9%", not
 * "100%", and a tiny share is "<0,1%", not "0%".
 */
export function formatPercent(ratio: Maybe<number>): string {
  if (!isNumber(ratio)) return EMPTY;
  if (ratio > 0 && ratio < 0.0005) return "<0,1%";
  if (ratio < 1 && ratio >= 0.9995) return "99,9%";
  return `${groupDigits(ratio * 100, 1)}%`;
}

const CURRENCY_SIGNS: Readonly<Record<string, string>> = { USD: "$", EUR: "€", RUB: "₽" };

/** A sum of money: the API sends it as text ("12.50"), because a decimal number is not exact in JSON. */
export type Amount = number | string;

const toNumber = (amount: Maybe<Amount>): Maybe<number> => (typeof amount === "string" ? parseFloat(amount) : amount);

/** Amount and unit apart, for tiles that print the unit smaller: { value: "12 400", unit: "so'm" }. */
export function moneyParts(amount: Maybe<Amount>, currency: string, compact = false): { value: string; unit: string } {
  const value = toNumber(amount);
  if (!isNumber(value)) return { value: EMPTY, unit: "" };
  const unit = currency === "UZS" ? t("unit.uzs") : (CURRENCY_SIGNS[currency] ?? currency);
  if (compact && Math.abs(value) >= 1_000_000) return { value: formatCompact(value), unit };
  if (currency === "UZS") return { value: groupDigits(value), unit };
  const text = groupDigits(value, 2);
  return { value: /,\d$/.test(text) ? `${text}0` : text, unit };
}

/** 12400 UZS -> "12 400 so'm", 12.5 USD -> "12,50 $" (the sign goes last, as Uzbek locale data prescribes). */
export function formatMoney(amount: Maybe<Amount>, currency: string): string {
  const parts = moneyParts(amount, currency);
  return parts.unit ? `${parts.value}${NBSP}${parts.unit}` : parts.value;
}

/** Seconds -> the two largest units: "45 daqiqa", "2 soat 15 daqiqa", "3 kun 4 soat". */
export function formatDuration(seconds: Maybe<number>): string {
  if (!isNumber(seconds) || seconds < 0) return EMPTY;
  const minutes = Math.round(seconds / 60);
  if (minutes < 1) return t("duration.under_minute");
  const hours = minutes < 1440 ? Math.floor(minutes / 60) : Math.round(minutes / 60);
  const parts: [MessageKey, number][] =
    minutes < 1440
      ? [["duration.hours", hours], ["duration.minutes", minutes % 60]]
      : [["duration.days", Math.floor(hours / 24)], ["duration.hours", hours % 24]];
  return parts
    .filter(([, count]) => count > 0)
    .map(([key, count]) => tn(key, count))
    .join(" ");
}

/**
 * Working time: "45 daqiqa", "5 soat 20 daqiqa", "27 soat". Never days: 24 hours of work are not one day but almost
 * three.
 */
export function formatWorkTime(seconds: Maybe<number>): string {
  const isShort = !isNumber(seconds) || Math.round(seconds / 60) < 1440;
  return isShort ? formatDuration(seconds) : tn("duration.hours", Math.round(seconds / 3600));
}

const dayNumber = (day: Day) => Number(day.slice(8, 10));

/** Day and month in the order of the language. */
const dayAndMonth = (day: Day, isShort: boolean) =>
  t(isShort ? "date.day_short" : "date.day", {
    day: dayNumber(day),
    month: t(`${isShort ? "month_short" : "month"}.${Number(day.slice(5, 7))}` as MessageKey),
  });

/** "22-dekabr"; a day of another year keeps the year: "2025-yil 22-dekabr". */
export function formatDay(day: Maybe<Day>): string {
  if (!day || !isDay(day)) return EMPTY;
  const text = dayAndMonth(day, false);
  return day.slice(0, 4) === today().slice(0, 4) ? text : t("date.with_year", { year: day.slice(0, 4), day: text });
}

/** "2026-yil 1-avgust": a day that is part of a rule is named with its year. */
export function formatDayOfYear(day: Maybe<Day>): string {
  if (!day || !isDay(day)) return EMPTY;
  return t("date.with_year", { year: day.slice(0, 4), day: dayAndMonth(day, false) });
}

/** "22-dek", for chart axes. */
export function formatDayShort(day: Maybe<Day>): string {
  if (!day || !isDay(day)) return EMPTY;
  return dayAndMonth(day, true);
}

/** "22-dekabr, seshanba": the weekday explains most dips in a daily chart. */
export function formatDayWithWeekday(day: Maybe<Day>): string {
  if (!day || !isDay(day)) return EMPTY;
  return `${formatDay(day)}, ${t(`weekday.${weekday(day)}` as MessageKey)}`;
}

function parseMoment(iso: Maybe<string>): { day: Day; time: string } | null {
  if (!iso) return null;
  const moment = new Date(iso);
  return Number.isNaN(moment.getTime()) ? null : toTashkent(moment);
}

const numericDate = (day: Day) => day.split("-").reverse().join(".");

/** "22.12.2026" from a day or from a UTC moment. */
export function formatDate(value: Maybe<string>): string {
  if (value && isDay(value)) return numericDate(value);
  const local = parseMoment(value);
  return local ? numericDate(local.day) : EMPTY;
}

/** Moment as people say it: "Bugun 09:41", "Kecha 18:05", "20-dekabr 11:30", "05.11.2025 10:00". */
export function formatDateTime(iso: Maybe<string>): string {
  const local = parseMoment(iso);
  if (!local) return EMPTY;
  const now = today();
  if (local.day === now) return `${t("date.today")} ${local.time}`;
  if (local.day === addDays(now, -1)) return `${t("date.yesterday")} ${local.time}`;
  const sameYear = local.day.slice(0, 4) === now.slice(0, 4);
  return `${sameYear ? formatDay(local.day) : numericDate(local.day)} ${local.time}`;
}

/** "22-dekabr", "16–22-dekabr", "28-noyabr – 4-dekabr", short "16–22-dek"; numeric when another year is involved. */
export function formatPeriod(from: Day, to: Day, isShort = false): string {
  const format = isShort ? formatDayShort : formatDay;
  if (from === to) return format(from);
  const year = today().slice(0, 4);
  if (from.slice(0, 4) !== year || to.slice(0, 4) !== year) return `${numericDate(from)} – ${numericDate(to)}`;
  if (from.slice(0, 7) === to.slice(0, 7)) return `${dayNumber(from)}–${format(to)}`;
  return `${format(from)} – ${format(to)}`;
}

/**
 * "+998001234567" -> "+998 00 123 45 67". Masked and foreign numbers are shown as they came. Like any number, a phone
 * number stays on one line: its spaces are non-breaking.
 */
export function formatPhone(phone: Maybe<string>): string {
  if (!phone) return EMPTY;
  const uzbek = /^(\+998)(\d{2})(\d{3})(\d{2})(\d{2})$/.exec(phone);
  return uzbek ? uzbek.slice(1).join(NBSP) : phone.replaceAll(" ", NBSP);
}

/** Size of a file: 21967 -> "21 KB", 1258291 -> "1,2 MB". Never "0 KB": an empty file would be a mistake. */
export function formatFileSize(bytes: Maybe<number>): string {
  if (!isNumber(bytes)) return EMPTY;
  const kilobytes = bytes / 1024;
  return kilobytes < 1000
    ? `${groupDigits(Math.max(1, kilobytes))}${NBSP}${t("unit.kilobyte")}`
    : `${groupDigits(kilobytes / 1024, 1)}${NBSP}${t("unit.megabyte")}`;
}
