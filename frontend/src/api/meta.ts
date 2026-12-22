import { useApiQuery } from "./query";
import type { Schema } from "./types";

/** What every page needs: options of the filters, days with data and how fresh each source is. */
export type Meta = Schema<"Meta">;

/** Kinds of files that are imported; also the names of the data sources on the screen. */
export type ImportKind = Schema<"ImportKind">;

export type Freshness = Schema<"SourceFreshness">;

export function useMeta() {
  return useApiQuery<Meta>("/api/meta", { staleTime: 5 * 60_000 });
}
