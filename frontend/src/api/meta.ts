import type { Day } from "@/lib/dates";
import { useApiQuery } from "./query";

export interface NamedOption {
  id: number;
  name: string;
}

export interface DistrictOption extends NamedOption {
  region: string;
}

/** Kinds of files that are imported; also the names of the data sources on the screen. */
export type ImportKind = "telegram" | "sheet" | "voucher" | "attendance" | "ads";

export interface Freshness {
  kind: ImportKind;
  last_import_at: string | null;
  is_stale: boolean;
}

/** What every page needs: options of the filters, days with data and how fresh each source is. */
export interface Meta {
  courses: NamedOption[];
  districts: DistrictOption[];
  sources: NamedOption[];
  operators: NamedOption[];
  first_day: Day | null;
  last_day: Day | null;
  freshness: Freshness[];
}

export function useMeta() {
  return useApiQuery<Meta>("/api/meta", { staleTime: 5 * 60_000 });
}
