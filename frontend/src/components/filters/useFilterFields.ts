import { type Meta, useMeta } from "@/api/meta";
import { useCan } from "@/hooks/useAuth";
import { t } from "@/i18n";
import { type FilterField, UNKNOWN_ID } from "@/lib/filters";

export interface FilterOption {
  id: number;
  name: string;
  /** Heading above the option: districts are grouped by region. */
  group?: string;
}

export interface FieldInfo {
  field: FilterField;
  label: string;
  /** What can be chosen; empty until /api/meta has answered. */
  options: readonly FilterOption[];
  /** Name of a chosen option; null while the options are still loading. */
  nameOf: (id: number) => string | null;
}

interface KnownOption extends FilterOption {
  /** Retired entries are not offered any more, but a link may still contain them. */
  is_active: boolean;
}

function knownOptions(field: FilterField, meta: Meta): KnownOption[] {
  // The source of a lead is always known; the other three may not have been recognised.
  if (field === "source") return meta.sources.map((source) => ({ ...source, is_active: true }));
  const unknown = { id: UNKNOWN_ID, name: t(`filter.unknown.${field}`), is_active: true };
  if (field === "district") return [...meta.districts.map((district) => ({ ...district, group: district.region })), unknown];
  return [...(field === "course" ? meta.courses : meta.operators), unknown];
}

/** Fields the user may filter by, with their options. An operator sees only own leads, so has no operator filter. */
export function useFilterFields(fields: readonly FilterField[]): FieldInfo[] {
  const { data: meta } = useMeta();
  const canSeeAll = useCan()("all:view");
  return fields
    .filter((field) => field !== "operator" || canSeeAll)
    .map((field) => {
      const known = meta ? knownOptions(field, meta) : [];
      return {
        field,
        label: t(`filter.${field}`),
        options: known.filter((option) => option.is_active),
        nameOf: (id) =>
          meta ? (known.find((option) => option.id === id)?.name ?? t("filter.removed_option", { id })) : null,
      };
    });
}
