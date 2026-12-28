/** What every test of a page needs: the demo accounts, a strict browser and the API's own answers to compare with. */
import { test as base, expect, type Page } from "@playwright/test";

export const PASSWORD = process.env.E2E_PASSWORD ?? "demo-parol-2026";

/** The accounts of `python -m app.cli demo`, one per role. */
export type Account = "admin" | "rahbar" | "operator";

/** Every test also fails on a console error, on a violation of the content policy and on a call to another site. */
export const test = base.extend<{ strict: undefined }>({
  strict: [
    async ({ page, baseURL }, use) => {
      const problems: string[] = [];
      page.on("pageerror", (error) => problems.push(error.message));
      page.on("console", (message) => {
        // The browser itself reports every refused call; refusals are a normal part of some tests.
        const isRefusal = message.text().startsWith("Failed to load resource");
        if (message.type() === "error" && !isRefusal) problems.push(message.text());
      });
      page.on("request", (request) => {
        const url = request.url();
        if (!url.startsWith(baseURL ?? "") && !/^(data|blob):/.test(url)) problems.push(`external request: ${url}`);
      });
      await use(undefined);
      expect(problems).toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };

export const isPhone = () => test.info().project.name === "phone";

/** Signs in without the form: the page finds the refresh cookie and asks for its own access token. */
export async function signIn(page: Page, login: Account): Promise<DemoApi> {
  const response = await page.request.post("/api/auth/login", { data: { login, password: PASSWORD } });
  expect(response.status()).toBe(200);
  const { access_token: token } = (await response.json()) as { access_token: string };
  return new DemoApi(page, token);
}

/** Calls the API directly, so that a test can compare the screen with the answer of the server, or prepare something. */
export class DemoApi {
  constructor(
    private readonly page: Page,
    private readonly token: string,
  ) {}

  async get<Answer>(path: string): Promise<Answer> {
    const response = await this.page.request.get(path, { headers: { Authorization: `Bearer ${this.token}` } });
    expect(response.status(), path).toBe(200);
    return (await response.json()) as Answer;
  }

  async post<Answer>(path: string, data: unknown): Promise<Answer> {
    const response = await this.page.request.post(path, { data, headers: { Authorization: `Bearer ${this.token}` } });
    expect(response.ok(), path).toBe(true);
    return (await response.json()) as Answer;
  }

  async delete(path: string): Promise<void> {
    const response = await this.page.request.delete(path, { headers: { Authorization: `Bearer ${this.token}` } });
    expect(response.status(), path).toBe(204);
  }
}
