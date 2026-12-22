import { useCallback, useMemo } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { today } from "@/lib/dates";
import { type Filters, keepFilterParams, NO_IDS, parseFilters, toQueryString, toUrlParams } from "@/lib/filters";

export interface FiltersApi extends Filters {
  /** `from=…&to=…&course_id=…`: append it to an API path. Changes only when the filters do. */
  queryString: string;
  /** Changes some of the filters; the rest stays. */
  update: (patch: Partial<Filters>) => void;
  /** Removes everything except the period. */
  clear: () => void;
}

/** Filters of the current page. They live in the address, so a reload, a link and "back" keep them. */
export function useFilters(): FiltersApi {
  const { pathname, search } = useLocation();
  const navigate = useNavigate();
  const now = today();
  const filters = useMemo(() => parseFilters(new URLSearchParams(search), now), [search, now]);

  const update = useCallback(
    (patch: Partial<Filters>) => {
      const params = toUrlParams({ ...filters, ...patch });
      // Parameters of the page itself (search text, sorting) stay; the page number belongs to the old list.
      const kept = keepFilterParams(new URLSearchParams(search));
      for (const [name, value] of new URLSearchParams(search)) {
        if (!kept.has(name) && name !== "page") params.append(name, value);
      }
      // flushSync: a ticked check box must stay ticked, not jump back until the router has caught up.
      void navigate(
        { pathname, search: params.toString() },
        { replace: true, preventScrollReset: true, flushSync: true },
      );
    },
    [filters, navigate, pathname, search],
  );

  const clear = useCallback(() => update({ ids: NO_IDS }), [update]);

  return useMemo(
    () => ({ ...filters, queryString: toQueryString(filters), update, clear }),
    [filters, update, clear],
  );
}

/**
 * Builds a link to another page that keeps the current filters:
 * `link("/lidlar", { operator_id: "5" })` -> "/lidlar?period=today&operator_id=5".
 * A parameter given here replaces the current one with the same name.
 */
export function useFilteredLink(): (path: string, extra?: Readonly<Record<string, string>>) => string {
  const { search } = useLocation();
  return useCallback(
    (path, extra = {}) => {
      const params = keepFilterParams(new URLSearchParams(search));
      for (const [name, value] of Object.entries(extra)) params.set(name, value);
      const text = params.toString();
      return text ? `${path}?${text}` : path;
    },
    [search],
  );
}
