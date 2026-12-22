/**
 * How Telegram opened the panel as a Mini App (TZ 4.16): for whom, in which version of the app, with which colours.
 *
 * It says so in the address after `#`, a part that browsers never send to a server. From there it is taken away at
 * once: addresses get copied and shared, and whoever has `initData` can open the panel in the name of its user until it
 * expires. It is kept in `sessionStorage` instead, as Telegram's own script does it, because a reload must not end the
 * session. That storage belongs to this one window and goes with it; `localStorage` and cookies would be shared by all
 * Telegram accounts of the phone.
 */
import { isInTelegram } from "./telegram-bridge";

/** Also read by public/theme-init.js. */
const LAUNCH_KEY = "tta-telegram";
const SESSION_KEY = "tta-telegram-session";

/** Access can throw: a browser may close its storage to the frame of Telegram Web. A reload then starts from nothing. */
function kept(key: string): string | null {
  try {
    return sessionStorage.getItem(key);
  } catch {
    return null;
  }
}

function keep(key: string, value: string | null): void {
  try {
    if (value === null) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, value);
  } catch {
    // Until the next reload everything works without it.
  }
}

const inAddress = () => new URLSearchParams(window.location.hash.slice(1));
const isLaunch = (params: URLSearchParams) => [...params.keys()].some((name) => name.startsWith("tgWebApp"));

/** A new launch replaces the one before as a whole. Nothing of it may be left: it could be another person's. */
function readLaunch(): URLSearchParams {
  const params = inAddress();
  if (!isLaunch(params)) return new URLSearchParams(isInTelegram ? (kept(LAUNCH_KEY) ?? "") : "");
  window.history.replaceState(window.history.state, "", window.location.pathname + window.location.search);
  if (isInTelegram) {
    keep(LAUNCH_KEY, params.toString());
    keep(SESSION_KEY, null);
  }
  return params;
}

const launch = readLaunch();

// The app may show another launch in the same window. Only the part after `#` changes then, so the page would stay.
if (isInTelegram) {
  window.addEventListener("hashchange", () => {
    if (isLaunch(inAddress())) window.location.reload();
  });
}

/** Signed by Telegram; whether it is genuine, only the server can tell. Empty when Telegram does not say who it is. */
export const initData = isInTelegram ? (launch.get("tgWebAppData") ?? "") : "";

/** Downloads and the sizes of the system bars came with version 8.0 of the Bot API (November 2024). */
export const isRecentApp = Number.parseInt(launch.get("tgWebAppVersion") ?? "", 10) >= 8;

/**
 * What gives this window its session. Outside of Telegram that is always the refresh cookie. Inside, it is Telegram's
 * word for who has opened the panel, or the cookie of a password that was typed in this very window. Any other cookie
 * may be of somebody else who uses Telegram on this phone. After "Chiqish" it is nothing, also after a reload.
 */
export type SessionSource = "telegram" | "cookie" | "none";

let source: SessionSource = isInTelegram ? ((kept(SESSION_KEY) as SessionSource | null) ?? "telegram") : "cookie";

export const sessionSource = (): SessionSource => source;

export function setSessionSource(next: SessionSource): void {
  if (!isInTelegram) return;
  source = next;
  keep(SESSION_KEY, next);
}

/** The theme of the launch, or the last one that Telegram has told since then. */
export function readTheme(): unknown {
  try {
    return JSON.parse(launch.get("tgWebAppThemeParams") ?? "null");
  } catch {
    return null;
  }
}

export function keepTheme(theme: unknown): void {
  launch.set("tgWebAppThemeParams", JSON.stringify(theme));
  if (isInTelegram) keep(LAUNCH_KEY, launch.toString());
}
