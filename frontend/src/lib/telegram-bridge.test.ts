import { afterEach, beforeEach, expect, test, vi } from "vitest";

/** The module looks for Telegram once, when it is loaded: every test loads it anew. */
const load = () => {
  vi.resetModules();
  return import("./telegram-bridge");
};

type Receive = (type: string, data?: unknown) => void;
interface Globals {
  Telegram?: { WebView: { receiveEvent: Receive } };
  TelegramGameProxy?: { receiveEvent: Receive };
  TelegramGameProxy_receiveEvent?: Receive;
}
const globals = globalThis as unknown as Globals;

/** Another window, in place of the page that shows the panel in a frame. */
let telegramWeb: Window;

beforeEach(() => {
  const frame = document.body.appendChild(document.createElement("iframe"));
  telegramWeb = frame.contentWindow as Window;
});
afterEach(() => {
  vi.unstubAllGlobals();
  document.body.replaceChildren();
  delete globals.Telegram;
  delete globals.TelegramGameProxy;
  delete globals.TelegramGameProxy_receiveEvent;
});

test("an app gets events through the object it has put into the page, called as its method", async () => {
  const app = {
    calls: [] as string[][],
    postEvent(...call: string[]) {
      this.calls.push(call);
    },
  };
  vi.stubGlobal("TelegramWebviewProxy", app);
  const { isInTelegram, postEvent } = await load();
  expect(isInTelegram).toBe(true);
  postEvent("web_app_expand");
  postEvent("web_app_setup_back_button", { is_visible: true });
  expect(app.calls).toEqual([
    ["web_app_expand", "null"],
    ["web_app_setup_back_button", '{"is_visible":true}'],
  ]);
});

test("an app tells its events to a function of the page, wherever it looks for it", async () => {
  vi.stubGlobal("TelegramWebviewProxy", { postEvent: vi.fn() });
  const { onEvent } = await load();
  const listener = vi.fn();
  onEvent("theme_changed", listener);
  globals.Telegram?.WebView.receiveEvent("theme_changed", 1);
  globals.TelegramGameProxy?.receiveEvent("theme_changed", 2);
  globals.TelegramGameProxy_receiveEvent?.("theme_changed", 3);
  globals.Telegram?.WebView.receiveEvent("something_new", 4);
  expect(listener.mock.calls).toEqual([[1], [2], [3]]);
});

test("where there is only `external.notify`, an event is one message", async () => {
  const notify = vi.fn();
  vi.stubGlobal("external", { notify });
  (await load()).postEvent("web_app_open_link", { url: "https://panel.example.uz/" });
  expect(notify).toHaveBeenCalledExactlyOnceWith(
    '{"eventType":"web_app_open_link","eventData":{"url":"https://panel.example.uz/"}}',
  );
});

test("in a frame events go to Telegram Web and to no other site", async () => {
  const send = vi.spyOn(telegramWeb, "postMessage").mockImplementation(() => undefined);
  vi.stubGlobal("parent", telegramWeb);
  const { isInTelegram, postEvent } = await load();
  expect(isInTelegram).toBe(true);
  postEvent("web_app_ready");
  expect(send).toHaveBeenCalledExactlyOnceWith('{"eventType":"web_app_ready","eventData":null}', "https://web.telegram.org");
  expect(globals.Telegram).toBeUndefined();
});

test("in a frame only the page around it is listened to, and only when it is Telegram Web", async () => {
  vi.stubGlobal("parent", telegramWeb);
  const { onEvent } = await load();
  const listener = vi.fn();
  onEvent("back_button_pressed", listener);
  const say = (data: unknown, { source = telegramWeb, origin = "https://web.telegram.org" } = {}) =>
    window.dispatchEvent(new MessageEvent("message", { source, origin, data }));

  const pressed = '{"eventType":"back_button_pressed"}';
  say(pressed, { origin: "https://web.telegram.org.example.uz" });
  say(pressed, { source: window });
  for (const noise of ["", "null", "[]", "not json", { eventType: "back_button_pressed" }]) say(noise);
  expect(listener).not.toHaveBeenCalled();
  say(pressed);
  expect(listener).toHaveBeenCalledOnce();
});

test("an ordinary browser has nobody to talk to", async () => {
  const { isInTelegram, postEvent } = await load();
  expect(isInTelegram).toBe(false);
  expect(() => postEvent("web_app_ready")).not.toThrow();
  expect(globals).not.toHaveProperty("Telegram");
});
