import { useCallback } from "react";
import { useSearchParams } from "react-router-dom";

/** New values by name; null removes a parameter, a list writes it several times. */
export type ParamPatch = Readonly<Record<string, string | readonly string[] | null>>;

/** Copy of the parameters with some of them changed. */
export function patchParams(params: URLSearchParams, patch: ParamPatch): URLSearchParams {
  const next = new URLSearchParams(params);
  for (const [name, value] of Object.entries(patch)) {
    next.delete(name);
    for (const text of value === null ? [] : [value].flat()) next.append(name, text);
  }
  return next;
}

/**
 * What a page keeps in its address besides the filters: which list it shows, the search text, the page number.
 *
 *     const [params, change] = usePageParams();
 *     change({ result: "found" });
 *
 * Like a change of filters it does not add a step for "back", and the list starts from its first page. Only a new
 * page of the list starts at the top of the screen.
 */
export function usePageParams(): [URLSearchParams, (patch: ParamPatch) => void] {
  const [params, setParams] = useSearchParams();
  const change = useCallback(
    (patch: ParamPatch) =>
      setParams((current) => patchParams(current, { page: null, ...patch }), {
        replace: true,
        preventScrollReset: !("page" in patch),
        // A chosen tab must stay chosen, not jump back until the router has caught up.
        flushSync: true,
      }),
    [setParams],
  );
  return [params, change];
}

/** Number of the list page in the address, counted from 1. */
export function pageNumber(params: URLSearchParams): number {
  const text = params.get("page") ?? "";
  return /^[1-9]\d{0,5}$/.test(text) ? Number(text) : 1;
}
