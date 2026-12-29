/** Makes the panel behave like a part of Telegram (TZ 4.16): full height, clear of the system bars, the app's own "back". */
import type { RouterProviderProps } from "react-router-dom";
import { isRecentApp } from "./telegram";
import { isInTelegram, onEvent, postEvent } from "./telegram-bridge";

type Router = RouterProviderProps["router"];

const root = document.documentElement;

/** Called once, when there is something to see: Telegram takes away its loading screen. */
export function startTelegram(router: Router): void {
  if (!isInTelegram) return;
  postEvent("web_app_ready");
  postEvent("web_app_expand");
  // Telegram takes a swipe down for "close" while the page stands at its top, as it does behind an open window. There
  // the same swipe scrolls a list back up. The header of Telegram can still be pulled down, and its button closes.
  postEvent("web_app_setup_swipe_behavior", { allow_vertical_swipe: false });
  if (isRecentApp) keepClearOfBars();
  connectBackButton(router);
  // At a computer only the user makes the window shorter, and the menu has to stay.
  if (window.matchMedia("(pointer: coarse)").matches) makeRoomForKeyboard();
}

/** The bars of the phone, and those of Telegram itself, may lie over the page: src/index.css leaves their room free. */
function keepClearOfBars(): void {
  for (const area of ["safe_area", "content_safe_area"]) {
    onEvent(`${area}_changed`, (data) => {
      for (const side of ["top", "bottom"]) {
        const size = (data as Record<string, unknown> | null)?.[side];
        if (typeof size === "number") root.style.setProperty(`--tg-${area.replaceAll("_", "-")}-inset-${side}`, `${size}px`);
      }
    });
    postEvent(`web_app_request_${area}`);
  }
}

/** The router numbers the pages of a visit; the one the panel was opened with has number 0 and nothing before it. */
const hasPageBefore = () => ((window.history.state as { idx?: number } | null)?.idx ?? 0) > 0;

const openDialog = () =>
  document.activeElement?.closest<HTMLDialogElement>("dialog[open]") ?? document.querySelector<HTMLDialogElement>("dialog[open]");

/**
 * "Back" of Telegram, and on Android that of the phone, which would close the panel as long as this button is not shown.
 * It closes an open window first, as people expect, and then goes to the page before.
 */
function connectBackButton(router: Router): void {
  let isShown: boolean | null = null; // not known: before a reload it may have been there
  const update = () => {
    const isNeeded = hasPageBefore() || openDialog() !== null;
    if (isNeeded === isShown) return;
    isShown = isNeeded;
    postEvent("web_app_setup_back_button", { is_visible: isShown });
  };
  router.subscribe(update);
  new MutationObserver(update).observe(document.body, { subtree: true, attributeFilter: ["open"] });
  onEvent("back_button_pressed", () => {
    // Like Esc: the window decides whether it closes or has a question first.
    const dialog = openDialog();
    if (dialog) dialog.dispatchEvent(new Event("cancel", { cancelable: true }));
    else void router.navigate(-1);
  });
  update();
}

/**
 * On Android the page gets shorter when the keyboard opens. Then the menu at the bottom goes (src/index.css), or it would
 * lie on the keys, and the field that is being filled in comes back into view.
 */
function makeRoomForKeyboard(): void {
  let { innerWidth: width, innerHeight: tallest } = window;
  window.addEventListener("resize", () => {
    if (window.innerWidth !== width) [width, tallest] = [window.innerWidth, 0]; // the phone was turned
    tallest = Math.max(tallest, window.innerHeight);
    const field = document.activeElement?.closest("input, textarea");
    const isOpen = Boolean(field) && window.innerHeight < tallest - 150;
    root.toggleAttribute("data-keyboard", isOpen);
    if (isOpen) field?.scrollIntoView({ block: "center" });
  });
}
