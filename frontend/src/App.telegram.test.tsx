/** The panel inside Telegram: who gets in, and what the others see. The server is a `fetch` stub, the app a stub as well. */
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { User } from "./api/auth";
import type { createQueryClient as CreateQueryClient } from "./api/query";
import type { ErrorParams } from "./api/errors";
import { sampleUser } from "./test-utils";

vi.setConfig({ testTimeout: 30_000 });

/** Invented, and not signed by anybody. */
const INIT_DATA = "user=%7B%22id%22%3A7000000001%7D&auth_date=1766380000&hash=abc";
const refusal = (status: number, code: string, params: ErrorParams = {}) =>
  Response.json({ detail: { code, params } }, { status });
const emptyMeta = { courses: [], districts: [], sources: [], operators: [], first_day: null, last_day: null, freshness: [] };

interface Call {
  path: string;
  token: string | null;
  body: unknown;
}
type Answer = (call: Call) => Response | Promise<Response>;

let server: Record<string, Answer>;
let calls: Call[];
const made = (path: string) => calls.filter((call) => call.path === path);
const app = { postEvent: vi.fn() };

/** Sessions are numbered: the token of the second one is "token-2". */
let sessions: number;
const session = (role: User["role"] = "rahbar", id = 1) => {
  sessions += 1;
  return Response.json({ access_token: `token-${sessions}`, expires_in: 1800, user: { ...sampleUser(role), id } });
};

beforeEach(() => {
  [calls, sessions] = [[], 0];
  server = {
    "/api/auth/telegram": () => session(),
    "/api/auth/refresh": () => session("admin", 2), // a cookie of somebody else at the same phone
    "/api/auth/logout": () => new Response(null, { status: 204 }),
    "/api/meta": () => Response.json(emptyMeta),
  };
  vi.stubGlobal("TelegramWebviewProxy", app);
  vi.stubGlobal("fetch", (path: string, { headers, body }: RequestInit) => {
    const call = {
      path,
      token: new Headers(headers).get("Authorization")?.replace("Bearer ", "") ?? null,
      body: typeof body === "string" ? (JSON.parse(body) as unknown) : null,
    };
    calls.push(call);
    const answer = server[path];
    return answer ? Promise.resolve().then(() => answer(call)) : new Promise(() => undefined);
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
  app.postEvent.mockClear();
  sessionStorage.clear();
  localStorage.clear();
});

/** What the test needs of the modules that were loaded for this window of Telegram. */
let api: { get: (path: string) => Promise<unknown> };
let queryClient: ReturnType<typeof CreateQueryClient>;

/** Opens the panel; `launch: null` is a reload of the same window. */
async function open(address = "/", launch: Record<string, string> | null = { tgWebAppData: INIT_DATA }) {
  cleanup();
  vi.resetModules();
  window.history.replaceState(null, "", launch ? `/#${new URLSearchParams({ tgWebAppVersion: "8.0", ...launch }).toString()}` : "/");
  const { App } = await import("./App");
  const { routes } = await import("./routes");
  ({ api } = await import("./api/client"));
  queryClient = (await import("./api/query")).createQueryClient();
  const router = createMemoryRouter(routes, { initialEntries: [address] });
  render(<App queryClient={queryClient} router={router} />);
  return () => router.state.location.pathname + router.state.location.search;
}

/** Patient, because every launch loads the code of its page anew. */
const heading = (name: string) => screen.findByRole("heading", { level: 1, name }, { timeout: 10_000 });
const press = (name: string) => userEvent.click(screen.getByRole("button", { name }));

async function signInWithPassword() {
  server["/api/auth/login"] = () => session("rahbar", 3);
  await userEvent.click(await screen.findByRole("link", { name: "Login va parol bilan kirish" }));
  await userEvent.type(await screen.findByLabelText("Login"), "botir");
  await userEvent.type(screen.getByLabelText("Parol"), "namuna-parol");
  await press("Kirish");
}

async function signOut() {
  await userEvent.click(screen.getAllByRole("button", { name: "Profil: Namunaev Botir" })[0] as HTMLElement);
  await press("Chiqish");
}

describe("getting in", () => {
  test("the user of Telegram needs no password and lands on the page of the link", async () => {
    const address = await open("/voronka?period=today");
    await heading("Voronka");
    expect(address()).toBe("/voronka?period=today");
    expect(made("/api/auth/telegram")).toEqual([{ path: "/api/auth/telegram", token: null, body: { init_data: INIT_DATA } }]);
    expect(made("/api/auth/refresh")).toEqual([]);
  });

  test("an expired token is replaced with the same data, and the old one shows that the session goes on", async () => {
    await open("/lidlar");
    await heading("Lidlar");
    server["/api/probe"] = ({ token }) => (token === "token-1" ? refusal(401, "not_authenticated") : Response.json("ok"));
    expect(await api.get("/api/probe")).toBe("ok");
    expect(made("/api/auth/telegram").map(({ token, body }) => [token, body])).toEqual([
      [null, { init_data: INIT_DATA }],
      ["token-1", { init_data: INIT_DATA }],
    ]);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Lidlar");
  });

  test("a server that does not answer is no refusal", async () => {
    server["/api/auth/telegram"] = () => Promise.reject(new TypeError("Failed to fetch"));
    await open();
    expect(await screen.findByRole("alert")).toHaveTextContent("Server javob bermadi.");
    server["/api/auth/telegram"] = () => session();
    await press("Qayta urinish");
    await heading("Bosh sahifa");
  });
});

describe("the gate", () => {
  test("an account that is not linked: the number to send, and another look after the administrator has linked it", async () => {
    server["/api/auth/telegram"] = () => refusal(403, "telegram_not_linked", { telegram_id: 7_000_000_123_456 });
    const user = userEvent.setup();
    const address = await open("/lidlar?period=30d");
    await heading("Telegram hisobingiz ulanmagan");
    expect(screen.getByText("7000000123456")).toBeInTheDocument(); // no spaces: it is typed into a field for numbers
    await user.click(screen.getByRole("button", { name: "Nusxalash" }));
    expect(await screen.findByRole("button", { name: "Nusxalandi" })).toBeInTheDocument();
    expect(await navigator.clipboard.readText()).toBe("7000000123456");
    expect(made("/api/auth/refresh")).toEqual([]); // somebody else's cookie is not tried

    server["/api/auth/telegram"] = () => session();
    await press("Qayta tekshirish");
    await heading("Lidlar");
    expect(address()).toBe("/lidlar?period=30d");
  });

  test.each([
    [refusal(401, "telegram_data_expired"), "Panel uzoq vaqt ochiq turdi", "Panelni yopish"],
    [refusal(401, "telegram_data_invalid"), "Telegram orqali kirish noto'g'ri sozlangan", null],
    [refusal(503, "telegram_not_configured"), "Telegram orqali kirish yoqilmagan", null],
    [refusal(429, "too_many_attempts", { retry_after_seconds: 60 }), "Telegram orqali kirib bo'lmadi", "Qayta tekshirish"],
  ])("%#: says what is wrong and always offers the password", async (answer, title, action) => {
    server["/api/auth/telegram"] = () => answer;
    await open();
    await heading(title);
    expect(screen.queryAllByRole("button").map(({ textContent }) => textContent)).toEqual(action ? [action] : []);
    await signInWithPassword();
    await heading("Bosh sahifa");
  });

  test("without a word about the user, for example from a button of the keyboard, the server is not asked", async () => {
    await open("/", {});
    await heading("Telegram kim ekaningizni aytmadi");
    expect(calls).toEqual([]);
    await press("Panelni yopish");
    expect(app.postEvent).toHaveBeenCalledExactlyOnceWith("web_app_close", "null");
  });

  test("data that expires while the panel is open: what to do, and nothing of the figures stays on the screen", async () => {
    await open("/lidlar");
    await heading("Lidlar");
    server["/api/auth/telegram"] = () => refusal(401, "telegram_data_expired");
    server["/api/probe"] = () => refusal(401, "not_authenticated");
    await act(() => api.get("/api/probe").catch(() => undefined));
    await heading("Panel uzoq vaqt ochiq turdi");
    expect(screen.queryByRole("navigation")).toBeNull();
  });

  test("an account that was unlinked meanwhile is out at the next renewal", async () => {
    await open("/lidlar");
    await heading("Lidlar");
    server["/api/auth/telegram"] = () => refusal(403, "telegram_not_linked", { telegram_id: 7_000_000_001 });
    server["/api/probe"] = () => refusal(401, "not_authenticated");
    await act(() => api.get("/api/probe").catch(() => undefined));
    await heading("Telegram hisobingiz ulanmagan");
  });
});

describe("a password inside Telegram", () => {
  beforeEach(() => (server["/api/auth/telegram"] = () => refusal(403, "telegram_not_linked", { telegram_id: 7_000_000_001 })));

  test("opens the page that was wanted, and its cookie serves this window, also after a reload", async () => {
    const address = await open("/voronka?period=30d");
    await signInWithPassword();
    await heading("Voronka");
    expect(address()).toBe("/voronka?period=30d");

    server["/api/auth/refresh"] = () => session("rahbar", 3);
    server["/api/probe"] = ({ token }) => (token === "token-1" ? refusal(401, "not_authenticated") : Response.json("ok"));
    expect(await api.get("/api/probe")).toBe("ok");
    expect(made("/api/auth/telegram")).toHaveLength(1);

    await open("/lidlar", null);
    await heading("Lidlar");
    expect(made("/api/auth/telegram")).toHaveLength(1);
  });

  test("is of no use to the next person who opens the panel at this phone", async () => {
    await open();
    await signInWithPassword();
    await heading("Bosh sahifa");
    calls = [];
    await open("/lidlar", { tgWebAppData: INIT_DATA.replace("7000000001", "7000000002") });
    await heading("Telegram hisobingiz ulanmagan");
    await open("/lidlar", {});
    await heading("Telegram kim ekaningizni aytmadi");
    expect(made("/api/auth/refresh")).toEqual([]);
  });

  test("where the frame of Telegram Web drops the cookie, the session ends with its token", async () => {
    await open("/lidlar");
    await signInWithPassword();
    await heading("Lidlar");
    server["/api/auth/refresh"] = () => refusal(401, "not_authenticated");
    server["/api/probe"] = () => refusal(401, "not_authenticated");
    await act(() => api.get("/api/probe").catch(() => undefined));
    await heading("Panelga kirish");
    expect(screen.getByRole("status")).toHaveTextContent("Sessiya muddati tugadi. Qaytadan kiring.");
  });
});

describe("signing out", () => {
  test("lasts until the panel is opened anew, also after a reload; coming back takes one tap", async () => {
    await open("/lidlar");
    await heading("Lidlar");
    queryClient.setQueryData(["/api/leads"], "phones");
    await signOut();
    await heading("Paneldan chiqdingiz");
    expect(made("/api/auth/logout").map(({ token }) => token)).toEqual(["token-1"]);
    expect(queryClient.getQueryData(["/api/leads"])).toBeUndefined();
    expect(localStorage).toHaveLength(0); // other windows of Telegram have sessions of their own

    // A call that was still on its way must not bring the session back.
    server["/api/late"] = () => refusal(401, "not_authenticated");
    await expect(api.get("/api/late")).rejects.toHaveProperty("status", 401);
    expect(made("/api/auth/telegram")).toHaveLength(1);

    await open("/lidlar", null);
    await heading("Paneldan chiqdingiz");
    expect(made("/api/auth/telegram")).toHaveLength(1);
    await press("Telegram orqali kirish");
    await heading("Lidlar");
    expect(made("/api/auth/telegram")).toHaveLength(2);
  });

  test("a new launch signs its user in again", async () => {
    await open();
    await heading("Bosh sahifa");
    await signOut();
    await heading("Paneldan chiqdingiz");
    await open();
    await heading("Bosh sahifa");
  });

  test("of a cookie in another window does not end a session of Telegram, but one with the same cookie", async () => {
    const elsewhere = () =>
      act(() => void window.dispatchEvent(new StorageEvent("storage", { key: "tta-signed-out", newValue: "1" })));
    await open("/lidlar");
    await heading("Lidlar");
    elsewhere();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Lidlar");

    server["/api/auth/telegram"] = () => refusal(503, "telegram_not_configured");
    await open("/lidlar");
    await signInWithPassword();
    await heading("Lidlar");
    elsewhere();
    await heading("Paneldan chiqdingiz");
  });
});
