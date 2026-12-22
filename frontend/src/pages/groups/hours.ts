/** Hours of a student against the hours the exam asks for, in words (docs/KORSATKICHLAR.md, «Xavf ostidagilar»). */
import type { Schema } from "@/api/types";
import type { MeterTone } from "@/components/ui/Meter";
import { t } from "@/i18n";
import { formatDay, formatNumber } from "@/lib/format";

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

const hoursText = (hours: number) => formatNumber(hours, 1);

/** Hours that the group still has before it. */
export const hoursLeft = ({ held_hours: held }: Pick<Student, "held_hours">, { group_hours: total }: Limits) =>
  Math.max(0, total - held);

/** Why a student will not be admitted, or may not be; null for somebody without a problem. */
export function describeShortage(student: Student, limits: Limits): string | null {
  const { attended_hours: attended, held_hours: held, mark } = student;
  const { min_attendance_hours: needed, group_hours: total } = limits;
  const left = hoursLeft(student, limits);
  if (mark === "not_admitted") {
    return t("groups.reason.not_admitted", { needed: hoursText(needed), missing: hoursText(roundUp(needed - attended)) });
  }
  if (mark === "impossible") {
    return t("groups.reason.impossible", { left: hoursText(left), best: hoursText(roundDown(attended + left)) });
  }
  if (mark === "pace") {
    return t("groups.reason.pace", {
      projected: hoursText(roundDown((attended / held) * total)),
      must: hoursText(roundUp(needed - attended)),
    });
  }
  return null;
}

export const TONES: Record<Mark, MeterTone> = {
  not_admitted: "danger",
  impossible: "danger",
  pace: "warn",
  good: "accent",
};

/** "104 / 120". The end is that of the exam rule: a group is finished when it has held so many hours. */
export const describeHours = ({ held_hours: held }: Pick<Group, "held_hours">, { group_hours: total }: Limits) =>
  t("groups.hours_of", { held: hoursText(held), total: hoursText(total) });

/**
 * The API sends the newest groups first. Of those that are still studying, the ones with the fewest lessons left come
 * first: there the time to do something runs out. Equal rows keep their order, so a group stays in one piece.
 */
export const endingSoonFirst = <Row extends Pick<Group, "held_hours">>(rows: readonly Row[]): Row[] =>
  [...rows].sort((a, b) => b.held_hours - a.held_hours);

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
