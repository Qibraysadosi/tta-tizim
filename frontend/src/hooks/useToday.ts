import { useSyncExternalStore } from "react";
import { today } from "@/lib/dates";

/** Asks again when the page is looked at and twice a minute: a phone stops timers while it sleeps. */
function watchDay(onChange: () => void): () => void {
  const timer = setInterval(onChange, 30_000);
  window.addEventListener("visibilitychange", onChange);
  return () => {
    clearInterval(timer);
    window.removeEventListener("visibilitychange", onChange);
  };
}

/** The day in Tashkent, also in a panel that was left open over midnight. */
export const useToday = () => useSyncExternalStore(watchDay, today);
