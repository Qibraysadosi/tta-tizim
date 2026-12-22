import { memo } from "react";
import type { Schema } from "@/api/types";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { formatNumber } from "@/lib/format";

interface SheetProps extends Pick<Schema<"Tabel">, "days" | "rows"> {
  /** Read out by a screen reader. */
  label: string;
}

/** Lines between all cells, as on paper. */
const CELL = "border-b border-r border-rule";
const HEAD = `${CELL} sticky top-0 z-20`;

/** The grey of a day off. */
const shade = (isWeekend = false) => (isWeekend ? "bg-ground" : "bg-sheet");

/** Empty: there was no lesson on this day; 0: the student was absent. */
const hours = (value: number | null) => (value === null ? "" : formatNumber(value, 2));

/**
 * The attendance sheet as it will be printed. It scrolls in a window of its own: the days stay on top and the names at
 * the left, otherwise nobody could tell whose hours of which day a cell in the middle shows.
 *
 * All rows are real: 450 students take a third of a second on a slow phone, and then the browser can search in them.
 * That is also why the sheet is remembered: a tap on the download button must not draw it again.
 */
export const Sheet = memo(function Sheet({ label, days, rows }: SheetProps) {
  return (
    <div
      role="region"
      aria-label={label}
      tabIndex={0}
      className="max-h-[max(20rem,calc(100dvh-27rem))] overflow-auto overscroll-x-contain border-y border-rule focus-visible:-outline-offset-2 lg:max-h-[max(20rem,calc(100dvh-20rem))]"
    >
      <table className="w-0 table-fixed border-separate border-spacing-0 text-center text-small lg:w-full">
        <caption className="sr-only">{label}</caption>
        <colgroup>
          <col className="w-9" />
          <col className="w-[9.5rem] lg:w-60" />
          {days.map(({ day }) => (
            <col key={day} className="w-[1.875rem] lg:w-auto" />
          ))}
          <col className="w-12" />
        </colgroup>
        <thead className="text-caption font-semibold">
          <tr>
            <th scope="col" className={cx(HEAD, "h-8 bg-sheet")}>
              {t("tabel.number")}
            </th>
            <th scope="col" className={cx(HEAD, "left-0 !z-30 bg-sheet px-2 text-left")}>
              {t("tabel.name")}
            </th>
            {days.map(({ day, is_weekend }) => (
              <th key={day} scope="col" className={cx(HEAD, shade(is_weekend))}>
                {Number(day.slice(8, 10))}
              </th>
            ))}
            <th scope="col" className={cx(HEAD, "bg-sheet")}>
              {t("tabel.total")}
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row, position) => (
            <tr key={row.id}>
              <td className={cx(CELL, "h-10 text-ink-3 lg:h-8")}>{position + 1}</td>
              <th scope="row" className={cx(CELL, "sticky left-0 z-10 bg-sheet px-2 text-left font-normal")}>
                {row.full_name}
              </th>
              {row.hours.map((value, index) => (
                <td key={days[index]?.day} className={cx(CELL, shade(days[index]?.is_weekend))}>
                  {hours(value)}
                </td>
              ))}
              <td className={cx(CELL, "font-semibold")}>{hours(row.total)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
});
