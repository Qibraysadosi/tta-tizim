import { type FiltersApi, useFilters } from "@/hooks/useFilters";
import { useIsWide } from "@/hooks/useMediaQuery";
import { t } from "@/i18n";
import { formatPeriod } from "@/lib/format";
import { type FilterField, type Filters } from "@/lib/filters";
import { FilterRow } from "./FilterRow";
import { FilterSheet } from "./FilterSheet";
import { type FieldInfo, useFilterFields } from "./useFilterFields";

export interface FilterViewProps {
  filters: FiltersApi;
  fields: readonly FieldInfo[];
  /** "7 kun", or the dates themselves for a custom period; null on a page without a period. */
  periodName: string | null;
}

const ALL_FIELDS: readonly FilterField[] = ["course", "district", "source", "operator"];

const nameOfPeriod = ({ period, from, to }: Filters) =>
  period === "custom" ? formatPeriod(from, to) : t(`period.${period}`);

/**
 * The filters of a page. Put it first inside `<Page>` and read the choice with `useFilters`:
 *
 *     const FIELDS = ["course", "source"] as const;
 *     const { queryString } = useFilters(FIELDS);
 *     const leads = useApiQuery<LeadPage>(`/api/leads?${queryString}`);
 *
 * `fields` lists the filters that make sense for the page; give `useFilters` the same list. `hasPeriod={false}` is
 * for data that know no dates, such as the study groups: a filter without any effect would only mislead.
 */
export function FilterBar({ fields = ALL_FIELDS, hasPeriod = true }: FilterBarProps) {
  const filters = useFilters(fields);
  const View = useIsWide() ? FilterRow : FilterSheet;
  return (
    <View filters={filters} fields={useFilterFields(fields)} periodName={hasPeriod ? nameOfPeriod(filters) : null} />
  );
}

interface FilterBarProps {
  fields?: readonly FilterField[];
  hasPeriod?: boolean;
}
