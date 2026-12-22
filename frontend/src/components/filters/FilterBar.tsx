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
  /** "7 kun", or the dates themselves for a custom period. */
  periodName: string;
}

const ALL_FIELDS: readonly FilterField[] = ["course", "district", "source", "operator"];

const nameOfPeriod = ({ period, from, to }: Filters) =>
  period === "custom" ? formatPeriod(from, to) : t(`period.${period}`);

/**
 * The filters of a page. Put it first inside `<Page>` and read the choice with `useFilters()`:
 *
 *     const { queryString } = useFilters();
 *     const leads = useApiQuery<LeadPage>(`/api/leads?${queryString}`);
 *
 * `fields` lists the filters that make sense for the page; the period is always there.
 */
export function FilterBar({ fields = ALL_FIELDS }: { fields?: readonly FilterField[] }) {
  const filters = useFilters();
  const View = useIsWide() ? FilterRow : FilterSheet;
  return <View filters={filters} fields={useFilterFields(fields)} periodName={nameOfPeriod(filters)} />;
}
