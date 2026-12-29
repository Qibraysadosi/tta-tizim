import { createBrowserRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

const root = document.documentElement;
const post = vi.fn<(type: string, data: string) => void>();
/** What Telegram was told, without the quiet ones. */
const told = (type?: string) =>
  post.mock.calls.filter(([name]) => !type || name === type).map(([name, data]) => (data === "null" ? name : `${name} ${data}`));

const tell = (type: string, data?: unknown) =>
  (globalThis as unknown as { Telegram: { WebView: { receiveEvent: (type: string, data: unknown) => void } } }).Telegram.WebView.receiveEvent(type, data);

/** Ends what the panel leaves running for as long as its window is open. */
const stops: (() => void)[] = [];

/** Opens the panel: the modules read the page once, when they are loaded. */
async function start(version = "8.0") {
  vi.resetModules();
  window.history.replaceState(null, "", `/#tgWebAppVersion=${version}`);
  const { startTelegram } = await import("./telegram-app");
  const router = createBrowserRouter([{ path: "*", element: null }]);
  stops.push(() => router.dispose());
  startTelegram(router);
  return router;
}

beforeEach(() => {
  vi.stubGlobal("TelegramWebviewProxy", { postEvent: post });
  const observe = vi.spyOn(MutationObserver.prototype, "observe");
  stops.push(() => {
    for (const observer of observe.mock.contexts as MutationObserver[]) observer.disconnect();
  });
});
afterEach(() => {
  for (const stop of stops.splice(0)) stop();
  vi.unstubAllGlobals();
  post.mockClear();
  sessionStorage.clear();
  document.body.replaceChildren();
  root.removeAttribute("style");
  root.removeAttribute("data-keyboard");
});

test("tells Telegram that it is ready and wants the full height", async () => {
  await start();
  const noWayBack = 'web_app_setup_back_button {"is_visible":false}';
  const opening = ["web_app_ready", "web_app_expand", 'web_app_setup_swipe_behavior {"allow_vertical_swipe":false}'];
  expect(told()).toEqual([...opening, "web_app_request_safe_area", "web_app_request_content_safe_area", noWayBack]);
  await start("7.10"); // knows nothing of safe areas
  expect(told().slice(6)).toEqual([...opening, noWayBack]);
});

test("does nothing in an ordinary browser", async () => {
  vi.unstubAllGlobals();
  const router = await start();
  await router.navigate("/lidlar");
  expect(post).not.toHaveBeenCalled();
});

test("leaves room for the bars that Telegram names", async () => {
  await start();
  tell("safe_area_changed", { top: 0, bottom: 24, left: 0, right: 0 });
  tell("content_safe_area_changed", { top: 46, bottom: 0 });
  tell("safe_area_changed", { bottom: "12px; background: red" });
  tell("safe_area_changed", null);
  expect(root.getAttribute("style")).toBe(
    "--tg-safe-area-inset-top: 0px; --tg-safe-area-inset-bottom: 24px; --tg-content-safe-area-inset-top: 46px; --tg-content-safe-area-inset-bottom: 0px;",
  );
});

describe("back", () => {
  const buttons = () => told("web_app_setup_back_button").map((call) => call.includes("true"));

  test("is offered as long as there is a page to go back to", async () => {
    const router = await start();
    expect(buttons()).toEqual([false]);
    await router.navigate("/lidlar");
    await router.navigate("/lidlar/7");
    expect(buttons()).toEqual([false, true]);
    tell("back_button_pressed");
    await vi.waitFor(() => expect(router.state.location.pathname).toBe("/lidlar"));
    expect(buttons()).toEqual([false, true]);
    tell("back_button_pressed");
    await vi.waitFor(() => expect(buttons()).toEqual([false, true, false]));
    expect(router.state.location.pathname).toBe("/");
  });

  test("closes an open window first, the uppermost of two, and leaves the page where it is", async () => {
    const router = await start();
    const [sheet, question] = [document.createElement("dialog"), document.createElement("dialog")];
    document.body.append(question, sheet); // the order on the page says nothing about which one is on top
    const asked: string[] = [];
    for (const [name, dialog] of [["sheet", sheet], ["question", question]] as const) {
      dialog.append(document.createElement("button"));
      dialog.addEventListener("cancel", (event) => {
        event.preventDefault();
        asked.push(name);
        dialog.close();
      });
    }
    sheet.showModal();
    await vi.waitFor(() => expect(buttons()).toEqual([false, true])); // the phone's own "back" would close the panel
    question.showModal();
    question.querySelector("button")?.focus();
    tell("back_button_pressed");
    expect(asked).toEqual(["question"]);
    sheet.querySelector("button")?.focus();
    tell("back_button_pressed");
    expect(asked).toEqual(["question", "sheet"]);
    await vi.waitFor(() => expect(buttons()).toEqual([false, true, false]));
    expect(router.state.location.pathname).toBe("/");
  });
});

describe("keyboard", () => {
  const resize = (width: number, height: number) => {
    Object.assign(window, { innerWidth: width, innerHeight: height });
    window.dispatchEvent(new Event("resize"));
  };
  const isOpen = () => root.hasAttribute("data-keyboard");
  const withPointer = (kind: "coarse" | "fine") =>
    vi.spyOn(window, "matchMedia").mockImplementation(
      (media) => Object.assign(new EventTarget(), { matches: media.includes(kind), media, onchange: null }) as unknown as MediaQueryList,
    );

  test("a computer has none: the menu stays when somebody makes the window smaller", async () => {
    withPointer("fine");
    Object.assign(window, { innerWidth: 390, innerHeight: 780 });
    await start();
    document.body.appendChild(document.createElement("input")).focus();
    resize(390, 420);
    expect(isOpen()).toBe(false);
  });

  test("while a field is filled in on a page that got shorter, the menu goes and the field is brought into view", async () => {
    withPointer("coarse");
    Object.assign(window, { innerWidth: 390, innerHeight: 780 });
    await start();
    const field = document.body.appendChild(document.createElement("input"));
    const into = vi.spyOn(field, "scrollIntoView");
    resize(390, 430);
    expect(isOpen()).toBe(false); // nothing is being typed: another window lies over Telegram
    field.focus();
    resize(390, 420);
    expect(isOpen()).toBe(true);
    expect(into).toHaveBeenCalledExactlyOnceWith({ block: "center" });
    resize(390, 780);
    expect(isOpen()).toBe(false);
    resize(780, 390); // the phone is turned
    expect(isOpen()).toBe(false);
    resize(780, 200);
    expect(isOpen()).toBe(true);
  });
});
