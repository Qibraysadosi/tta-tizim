/**
 * Hours of a student against the hours the exam asks for, in words (docs/KORSATKICHLAR.md, «Xavf ostidagilar»). What they
 * can still become is worked out by the API.
 */
import type { Schema } from "@/api/types";
import type { MeterTone } from "@/components/ui/Meter";
import { t } from "@/i18n";
import { EMPTY, formatDay, formatNumber } from "@/lib/format";

export type Group = Schema<"GroupRow">;
export type Student = Schema<"StudentRow">;
export type Limits = Schema<"ExamLimits">;
export type Mark = Schema<"ExamMark">;

/**
 * One decimal, rounded towards the bad news: 59.97 hours must not be read as "60 soat bo'ladi, 60 soat kerak". The
 * tiny shift undoes what binary fractions add to exact values such as 59.9.
 */
export const roundDown = (hours: number) => Math.floor(hours * 10 + 1e-6) / 10;
export const roundUp = (hours: number) => Math.ceil(hours * 10 - 1e-6) / 10;

const hoursText = (hours: number | null) => formatNumber(hours, 1);
const atMost = (hours: number | null) => hoursText(hours === null ? null : roundDown(hours));
const atLeast = (hours: number | null) => hoursText(hours === null ? null : roundUp(hours));

/** Why a student will not be admitted, or may not be; null for somebody without a problem. */
export function describeShortage(student: Student, { min_attendance_hours: needed }: Limits): string | null {
  const { mark, missing_hours: missing } = student;
  if (mark === "not_admitted") {
    return t("groups.reason.not_admitted", { needed: hoursText(needed), missing: atLeast(missing) });
  }
  if (mark === "impossible") {
    return t("groups.reason.impossible", { left: hoursText(student.left_hours), best: atMost(student.reachable_hours) });
  }
  if (mark === "pace") {
    return t("groups.reason.pace", { projected: atMost(student.projected_hours), must: atLeast(missing) });
  }
  return null;
}

export const TONES: Record<Mark, MeterTone> = {
  not_admitted: "danger",
  impossible: "danger",
  pace: "warn",
  good: "accent",
};

/**
 * "104 / 120". The end is that of the exam rule: a group is finished when it has held so many hours. A dash without
 * attendance: "0 / 120" would say that it has not begun.
 */
export const describeHours = ({ held_hours: held }: Pick<Group, "held_hours">, { group_hours: total }: Limits) =>
  held === null ? EMPTY : t("groups.hours_of", { held: hoursText(held), total: hoursText(total) });

/** When a group ends or ended; null when that is not known. */
export function describeEnd({ is_finished, days_left: days, last_lesson_on, ends_on }: Group): string | null {
  if (is_finished) {
    const day = last_lesson_on ?? ends_on;
    return day && t("groups.ended", { day: formatDay(day) });
  }
  if (days === null) return null;
  if (days === 0) return t("groups.ends_today");
  return days > 0 ? t("groups.days_left", { count: days }) : t("groups.overdue", { count: -days });
}
