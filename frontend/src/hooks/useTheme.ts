import { useSyncExternalStore } from "react";
import { getThemePreference, setThemePreference, subscribeTheme, type ThemePreference } from "@/lib/theme";

export function useTheme(): [ThemePreference, (next: ThemePreference) => void] {
  return [useSyncExternalStore(subscribeTheme, getThemePreference), setThemePreference];
}
