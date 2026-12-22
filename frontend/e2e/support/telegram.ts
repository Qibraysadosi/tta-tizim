/**
 * A stand-in for the apps of Telegram, so that the real ones are never asked. It opens the panel the way they do, with
 * launch data signed by an invented bot, and it remembers what the panel tells it. The server of the tests is started
 * with the same token (playwright.telegram.config.ts).
 */
import { createHmac } from "node:crypto";
import { expect, type Page } from "@playwright/test";

/** Belongs to no bot. */
export const BOT_TOKEN = "1000000001:synthetic-token-for-tests-only";

export const THEMES = {
  androidDay: { bg_color: "#ffffff", secondary_bg_color: "#f0f0f0", section_bg_color: "#ffffff", text_color: "#222222", button_color: "#50a8eb", button_text_color: "#ffffff" },
  iphoneNight: { bg_color: "#000000", secondary_bg_color: "#1c1c1d", section_bg_color: "#2c2c2e", text_color: "#ffffff", button_color: "#3e88f7", button_text_color: "#ffffff" },
  computerNight: { bg_color: "#17212b", secondary_bg_color: "#232e3c", section_bg_color: "#17212b", text_color: "#f5f5f5", button_color: "#5288c1", button_text_color: "#ffffff" },
};

const hmac = (key: string | Buffer, text: string) => createHmac("sha256", key).update(text).digest();

interface Launch {
  /** Who opens the panel; without a user Telegram does not say it, as after a button of the keyboard. */
  user?: number;
  token?: string;
  hoursAgo?: number;
  version?: string;
  platform?: "android" | "ios" | "tdesktop" | "weba";
  theme?: Record<string, string>;
}

/** The part of the address after `#`, as https://core.telegram.org/bots/webapps describes it (checked 2026-12-22). */
export function launchParams({ user, token = BOT_TOKEN, hoursAgo = 0, ...app }: Launch): string {
  const params = new URLSearchParams();
  if (user !== undefined) {
    const fields: Record<string, string> = {
      auth_date: String(Math.floor(Date.now() / 1000) - hoursAgo * 3600),
      query_id: "AAF-sinov",
      user: JSON.stringify({ id: user, first_name: "Sinov & Ko'k", language_code: "uz" }),
    };
    const lines = Object.keys(fields).sort().map((name) => `${name}=${fields[name] ?? ""}`);
    const hash = hmac(hmac("WebAppData", token), lines.join("\n")).toString("hex");
    params.set("tgWebAppData", new URLSearchParams({ ...fields, hash }).toString());
  }
  params.set("tgWebAppVersion", app.version ?? "8.0");
  params.set("tgWebAppPlatform", app.platform ?? "android");
  params.set("tgWebAppThemeParams", JSON.stringify(app.theme ?? THEMES.androidDay));
  return params.toString();
}

/** The app on a phone or a computer: puts its object into every page before the page's own code runs. */
export class TelegramApp {
  /** "web_app_ready", or with data: 'web_app_setup_back_button {"is_visible":true}'. */
  readonly events: string[] = [];

  private constructor(private readonly page: Page) {}

  static async install(page: Page): Promise<TelegramApp> {
    const app = new TelegramApp(page);
    await page.exposeFunction("tellTelegram", (type: string, data: string) => {
      app.events.push(data === "null" ? type : `${type} ${data}`);
    });
    await page.addInitScript(() => {
      const { tellTelegram } = window as unknown as { tellTelegram: (type: string, data: string) => void };
      Object.assign(window, { TelegramWebviewProxy: { postEvent: tellTelegram } });
    });
    return app;
  }

  /** Opens the panel for this launch; `path` as in a link to one of its pages. */
  async open(launch: Launch, path = "/"): Promise<void> {
    await this.page.goto(`${path}#${launchParams(launch)}`);
  }

  /** Waits for an event of this kind and returns its data. */
  async told<Data>(type: string): Promise<Data> {
    await expect.poll(() => this.events.filter((event) => event.startsWith(type)).length).toBeGreaterThan(0);
    return JSON.parse((this.events.filter((event) => event.startsWith(type)).at(-1) ?? "").slice(type.length) || "null") as Data;
  }

  /** The app tells the page something. */
  async tell(type: string, data: unknown = null): Promise<void> {
    await this.page.evaluate(
      ([name, value]) => {
        const { Telegram } = window as unknown as { Telegram: { WebView: { receiveEvent: (type: string, data: unknown) => void } } };
        Telegram.WebView.receiveEvent(name, value);
      },
      [type, data] as const,
    );
  }
}
