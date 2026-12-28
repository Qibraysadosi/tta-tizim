import { useCallback, useSyncExternalStore } from "react";

export function useMediaQuery(query: string): boolean {
  const subscribe = useCallback(
    (onChange: () => void) => {
      const media = window.matchMedia(query);
      media.addEventListener("change", onChange);
      return () => media.removeEventListener("change", onChange);
    },
    [query],
  );
  return useSyncExternalStore(subscribe, () => window.matchMedia(query).matches);
}

/** The wide layout: sidebar, real tables, filters in one row. Same width as `lg` in tailwind.config.ts. */
export const useIsWide = () => useMediaQuery("(min-width: 1024px)");

/** The wide layout with little room beside the menu: a tablet on its side, a small laptop. `xl` of tailwind.config.ts ends it. */
export function useIsTablet(): boolean {
  const isWide = useIsWide();
  const isDesktop = useMediaQuery("(min-width: 1280px)");
  return isWide && !isDesktop;
}
