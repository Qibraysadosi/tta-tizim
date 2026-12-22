/**
 * Talks to the Telegram app that shows the panel, in the few messages of its documented protocol that the panel needs
 * (https://core.telegram.org/api/web-events and https://core.telegram.org/api/bots/webapps, checked 2026-12-22).
 *
 * Telegram's own script would do the same, but with every right of the page: a stranger's code beside people's names and
 * phone numbers, 120 kB of it. What comes in here is never trusted with more than colours, paddings and the way back;
 * who the user is, the server finds out from signed data.
 */

/** Telegram for browsers shows the panel in a frame. Messages may hold the address of a file: they are for it alone. */
const TELEGRAM_WEB = "https://web.telegram.org";

type Receive = (type: string, data: unknown) => void;

/** What the apps put into the page (first two), and where they look for a function to call (the others). */
interface TelegramWindow {
  TelegramWebviewProxy?: { postEvent: (type: string, data: string) => void };
  external?: { notify?: (message: string) => void };
  /** Phones */
  Telegram?: { WebView: { receiveEvent: Receive } };
  /** Computers */
  TelegramGameProxy?: { receiveEvent: Receive };
  /** Windows, where the page is told to use `external.notify` */
  TelegramGameProxy_receiveEvent?: Receive;
}

const host = window as unknown as TelegramWindow;
const isFramed = window.parent !== window;

function findChannel(): Receive | null {
  const { TelegramWebviewProxy: app, external } = host;
  // Called as methods of their objects: Android refuses a function that was taken out of its object.
  if (app) return (type, data) => app.postEvent(type, JSON.stringify(data));
  const message = (type: string, data: unknown) => JSON.stringify({ eventType: type, eventData: data });
  if (external?.notify) return (type, data) => external.notify?.(message(type, data));
  if (isFramed) return (type, data) => window.parent.postMessage(message(type, data), TELEGRAM_WEB);
  return null;
}

const send = findChannel();

/** The panel is open in a Telegram app or in the frame of Telegram Web; no other site may show it in a frame. */
export const isInTelegram = send !== null;

/** Tells Telegram something, for example `web_app_expand`. Does nothing outside of it. */
export function postEvent(type: string, data: unknown = null): void {
  send?.(type, data);
}

const listeners = new Map<string, (data: unknown) => void>();

/** Calls back when Telegram tells this, for example `theme_changed`. One listener for each kind of event. */
export function onEvent(type: string, listener: (data: unknown) => void): void {
  listeners.set(type, listener);
}

const receive: Receive = (type, data) => listeners.get(type)?.(data);

if (isFramed) {
  window.addEventListener("message", ({ source, origin, data }: MessageEvent<unknown>) => {
    if (source !== window.parent || origin !== TELEGRAM_WEB || typeof data !== "string") return;
    try {
      const { eventType, eventData } = JSON.parse(data) as { eventType: string; eventData?: unknown };
      receive(eventType, eventData);
    } catch {
      // Not one of these messages.
    }
  });
} else if (isInTelegram) {
  host.Telegram = { WebView: { receiveEvent: receive } };
  host.TelegramGameProxy = { receiveEvent: receive };
  host.TelegramGameProxy_receiveEvent = receive;
}
