import { useCallback } from "react";
import { NAVIGATION } from "@/components/layout/navigation";
import { useCan } from "./useAuth";
import { useFilteredLink } from "./useFilters";

export type OpenLink = (path: string, extra?: Readonly<Record<string, string>>) => string | undefined;

/**
 * Like `useFilteredLink`, but gives nothing for a page that is closed to this user: an operator sees the same figures
 * without a link that would only lead to a refusal. A page below one of the menu is open to whoever may open that one.
 */
export function useOpenLink(): OpenLink {
  const can = useCan();
  const link = useFilteredLink();
  return useCallback(
    (path, extra) => {
      const page = NAVIGATION.find((item) => item.path === path || path.startsWith(`${item.path}/`));
      return page && can(...page.anyOf) ? link(path, extra) : undefined;
    },
    [can, link],
  );
}
