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

export function writePreference(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Not saved: the choice lasts until the page is closed.
  }
}
