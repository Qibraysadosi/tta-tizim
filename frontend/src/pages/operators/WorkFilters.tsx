import { FilterBar } from "@/components/filters/FilterBar";
import { Segmented } from "@/components/ui/Segmented";
import { useFilters } from "@/hooks/useFilters";
import { t } from "@/i18n";
import type { FilterField, Period } from "@/lib/filters";

const LENGTHS = ["today", "7d", "30d"] as const;

/** The filters, and beside them a day, a week or a month with one tap (TZ 4.8, page 4). */
export function WorkFilters({ fields }: { fields: readonly FilterField[] }) {
  const { period, update } = useFilters(fields);
  return (
    <div className="lg:flex lg:flex-wrap lg:items-center lg:justify-between lg:gap-x-5 lg:gap-y-3">
      <FilterBar fields={fields} />
      <div className="px-4 pt-3 *:w-full lg:p-0 lg:*:w-auto">
        <Segmented<Period>
          wide
          label={t("operators.length")}
          value={period}
          onChange={(next) => update({ period: next })}
          options={LENGTHS.map((value) => ({ value, label: t(`operators.length.${value}`) }))}
        />
      </div>
    </div>
  );
}
