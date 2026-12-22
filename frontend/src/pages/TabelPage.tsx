import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { FilterBar } from "@/components/filters/FilterBar";
import { Page } from "@/components/layout/Page";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { Stepper } from "@/components/ui/Stepper";
import { LoadingCard, QueryCards } from "@/components/ui/states";
import { useFilters } from "@/hooks/useFilters";
import { usePageParams } from "@/hooks/usePageParams";
import { useToday } from "@/hooks/useToday";
import { t } from "@/i18n";
import { type Month, monthOptions, nameOf, readMonth, sheetPath, useStartMonth } from "./tabel/months";
import { NoAttendance } from "./tabel/NoAttendance";
import { SheetCard } from "./tabel/SheetCard";

const FIELDS = ["district"] as const;

/**
 * The Word file is made from the data of its moment, and the sheet on the screen must be the same. So it is read again
 * whenever the page is opened, for example after a signer was written in the settings; only not a second time right
 * after the search for the first month has read it.
 */
const FRESH_FOR = 1_000;

/** The monthly attendance sheet of a district: a look at it, and the Word file to be signed (TZ 2.7, 4.8 page 8). */
export default function TabelPage() {
  const now = useToday();
  const { ids, clear } = useFilters(FIELDS);
  const [params, change] = usePageParams();
  const chosen = readMonth(params, now);
  const start = useStartMonth(now, chosen === null);
  const month = chosen ?? start.data;
  const options = monthOptions(now, chosen);

  return (
    <Page title={t("nav.tabel")}>
      <div className="flex flex-col lg:flex-row lg:items-center lg:gap-2">
        <Stepper
          label={t("tabel.month")}
          options={options}
          value={month ?? options[0]?.value ?? ""}
          onChange={(next) => change({ month: next })}
          className="mx-4 mt-3 lg:m-0 lg:w-64"
        />
        <FilterBar fields={FIELDS} hasPeriod={false} />
      </div>
      <StaleBanner kinds={["attendance"]} />
      {month === undefined ? (
        <QueryCards query={start}>{() => null}</QueryCards>
      ) : (
        <MonthSheet month={month} districts={ids.district} onAnyDistrict={clear} />
      )}
    </Page>
  );
}

interface MonthSheetProps {
  month: Month;
  /** Empty: all of them. */
  districts: readonly number[];
  onAnyDistrict: () => void;
}

function MonthSheet({ month, districts, onAnyDistrict }: MonthSheetProps) {
  const now = useToday();
  const query = useApiQuery<Schema<"Tabel">>(sheetPath(month, districts), { staleTime: FRESH_FOR });
  return (
    <QueryCards query={query}>
      {(tabel) => {
        if (tabel.rows.length > 0) return <SheetCard tabel={tabel} month={month} districts={districts} />;
        // "Nobody" was the answer to the question before this one
        if (query.isPlaceholderData) return <LoadingCard />;
        return (
          <NoAttendance month={nameOf(month, now)} onAnyDistrict={districts.length > 0 ? onAnyDistrict : undefined} />
        );
      }}
    </QueryCards>
  );
}
