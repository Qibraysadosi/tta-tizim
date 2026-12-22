/**
 * Small per-device preferences (theme, language). Never tokens or personal data.
 *
 * Access can throw: Telegram Web opens the panel in a frame where the browser may block storage. The panel must
 * still work then, it only forgets the preference.
 */
export function readPreference(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

/** Calls back when another tab of this browser writes the key. */
export function watchPreference(key: string, onChange: () => void): () => void {
  const listener = (event: StorageEvent) => {
    if (event.key === key) onChange();
  };
  window.addEventListener("storage", listener);
  return () => window.removeEventListener("storage", listener);
}

export function writePreference(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Not saved: the choice lasts until the page is closed.
  }
}
