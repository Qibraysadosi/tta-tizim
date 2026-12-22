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
  /** Empty until /api/meta has answered. */
  options: readonly FilterOption[];
  /** Name of a chosen option; null while the options are still loading. */
  nameOf: (id: number) => string | null;
}

function optionsOf(field: FilterField, meta: Meta): FilterOption[] {
  const unknown = { id: UNKNOWN_ID, name: t(`filter.unknown.${field}`) };
  switch (field) {
    case "course":
      return [...meta.courses, unknown];
    case "district":
      return [...meta.districts.map(({ id, name, region }) => ({ id, name, group: region })), unknown];
    case "source":
      return [...meta.sources, unknown];
    case "operator":
      return [...meta.operators, unknown];
  }
}

/** Fields the user may filter by, with their options. An operator sees only own leads, so has no operator filter. */
export function useFilterFields(fields: readonly FilterField[]): FieldInfo[] {
  const { data: meta } = useMeta();
  const canSeeAll = useCan()("all:view");
  return fields
    .filter((field) => field !== "operator" || canSeeAll)
    .map((field) => {
      const options = meta ? optionsOf(field, meta) : [];
      return {
        field,
        label: t(`filter.${field}`),
        options,
        nameOf: (id) =>
          meta ? (options.find((option) => option.id === id)?.name ?? t("filter.removed_option", { id })) : null,
      };
    });
}
