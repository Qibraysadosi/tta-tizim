/**
 * Types of the API: `type Lead = Schema<"LeadRow">`. They are generated from the backend (`make api-types`), so a
 * change of the API that the interface does not follow is an error of the type check.
 */
import type { components } from "./schema";

export type Schema<Name extends keyof components["schemas"]> = components["schemas"][Name];
