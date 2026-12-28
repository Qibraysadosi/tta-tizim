/**
 * A stand-in for the backend inside the browser: every `/api/` call of the page is answered here, so the tests of
 * the shell need neither a server nor a database. All names are invented.
 */
import type { Page, Route } from "@playwright/test";

type Role = "admin" | "rahbar" | "operator";

const OPERATOR = ["overview:view", "own:view"];
const RAHBAR = [...OPERATOR, "all:view", "phones:view", "export"];
const PERMISSIONS: Record<Role, string[]> = {
  operator: OPERATOR,
  rahbar: RAHBAR,
  admin: [...RAHBAR, "import", "settings:manage", "users:manage", "tokens:manage"],
};

export const PASSWORD = "namuna-parol";

const named = (names: string[]) => names.map((name, index) => ({ id: index + 1, name, is_active: true }));

const districts = {
  "Toshkent shahri": ["Chilonzor", "Yashnobod", "Mirzo Ulug'bek", "Olmazor", "Sergeli", "Uchtepa", "Yunusobod"],
  "Toshkent viloyati": ["Zangiota", "Qibray", "Chirchiq", "Yangiyo'l", "Bo'stonliq"],
};

const DAY = 86_400_000;

const meta = (now: Date) => ({
  organization: { name: "Toshkent ta'lim akademiyasi", short_name: "TTA" },
  courses: named(["Buxgalteriya", "Kompyuter savodxonligi", "Mobilografiya", "Marketing", "Massaj", "Hamshiralik"]),
  districts: Object.entries(districts)
    .flatMap(([region, names]) => names.map((name) => ({ name, region })))
    .map((district, index) => ({ id: index + 1, ...district, is_active: true })),
  sources: named(["Meta forma", "Instagram bot", "Sayt"]),
  operators: named(["Dilnoza", "Sardor", "Malika"]),
  first_day: "2026-07-01",
  last_day: now.toISOString().slice(0, 10),
  has_work: true,
  freshness: [
    { kind: "telegram", last_import_at: now.toISOString(), is_stale: false },
    { kind: "voucher", last_import_at: new Date(now.getTime() - 9 * DAY).toISOString(), is_stale: true },
  ],
});

export class MockApi {
  /** "GET /api/meta", in the order of arrival. */
  readonly calls: string[] = [];
  /** Is there a refresh cookie? */
  hasSession = false;
  role: Role = "rahbar";
  /** Access tokens with another number are refused, as if they had expired. */
  validToken = 1;
  /** Seconds to wait after too many attempts; 0 means that signing in is allowed. */
  blockedFor = 0;
  /** Accepts the calls, but never answers. */
  isSilent = false;
  /** The data of the pages stays on its way instead of being refused: in a picture they are loading. */
  isLoading = false;
  /** The clock of the server; a browser whose clock is stopped needs a server that has stopped with it. */
  now?: Date;

  private lastToken = 0;

  static async install(
    page: Page,
    setup: Partial<Pick<MockApi, "hasSession" | "role" | "isSilent" | "isLoading" | "now">> = {},
  ): Promise<MockApi> {
    const api = Object.assign(new MockApi(), setup);
    await page.route(
      (url) => url.pathname.startsWith("/api/"),
      (route) => api.answer(route),
    );
    return api;
  }

  count(call: string): number {
    return this.calls.filter((made) => made === call).length;
  }

  private session() {
    this.lastToken += 1;
    this.validToken = this.lastToken;
    return {
      access_token: `token-${this.lastToken}`,
      expires_in: 900,
      user: {
        id: 1,
        full_name: "Namunaev Botir",
        login: "botir",
        role: this.role,
        operator_id: this.role === "operator" ? 3 : null,
        permissions: PERMISSIONS[this.role],
      },
    };
  }

  private answer(route: Route): Promise<void> {
    const request = route.request();
    const call = `${request.method()} ${new URL(request.url()).pathname}`;
    this.calls.push(call);
    if (this.isSilent) return Promise.resolve();
    const refuse = (status: number, code: string, params = {}) =>
      route.fulfill({ status, json: { detail: { code, params } } });

    switch (call) {
      case "POST /api/auth/login": {
        if (this.blockedFor > 0) {
          return refuse(429, "too_many_attempts", { retry_after_seconds: this.blockedFor });
        }
        const { password } = request.postDataJSON() as { password: string };
        if (password !== PASSWORD) return refuse(401, "login_failed");
        this.hasSession = true;
        return route.fulfill({ json: this.session() });
      }
      case "POST /api/auth/refresh":
        return this.hasSession ? route.fulfill({ json: this.session() }) : refuse(401, "not_authenticated");
      case "POST /api/auth/logout":
        this.hasSession = false;
        return route.fulfill({ status: 204 });
    }

    if (request.headers().authorization !== `Bearer token-${this.validToken}`) return refuse(401, "not_authenticated");

    switch (call) {
      case "POST /api/auth/password": {
        const { current_password } = request.postDataJSON() as { current_password: string };
        return current_password === PASSWORD ? route.fulfill({ status: 204 }) : refuse(400, "wrong_password");
      }
      case "GET /api/meta":
        return route.fulfill({ json: meta(this.now ?? new Date()) });
      default:
        return this.isLoading ? Promise.resolve() : refuse(404, "not_found");
    }
  }
}
