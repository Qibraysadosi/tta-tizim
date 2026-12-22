/** The panel as a whole: who gets in, where people land, what each role sees. The server is a `fetch` stub. */
import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { User } from "./api/auth";
import { api, setAccessToken } from "./api/client";
import { createQueryClient } from "./api/query";
import { App } from "./App";
import { routes } from "./routes";
import { sampleUser } from "./test-utils";

const refusal = (status: number, code: string, params = {}) => Response.json({ detail: { code, params } }, { status });
const session = (role: User["role"]) => Response.json({ access_token: "token", expires_in: 900, user: sampleUser(role) });
const emptyMeta = { courses: [], districts: [], sources: [], operators: [], first_day: null, last_day: null, freshness: [] };

type Answer = () => Response | Promise<Response>;

/** Answers by path. The data of the pages never arrives: what they do with it is tested with each page. */
let server: Record<string, Answer>;
const silence: Answer = () => new Promise(() => undefined);

beforeEach(() => {
  setAccessToken(null);
  server = {
    "/api/auth/refresh": () => refusal(401, "not_authenticated"),
    "/api/meta": () => Response.json(emptyMeta),
  };
  vi.stubGlobal("fetch", (path: string) => Promise.resolve().then(server[path] ?? silence));
});
afterEach(() => vi.unstubAllGlobals());

function open(address: string) {
  const router = createMemoryRouter(routes, { initialEntries: [address] });
  render(<App queryClient={createQueryClient()} router={router} />);
  return () => router.state.location.pathname + router.state.location.search;
}

const heading = (name: string) => screen.findByRole("heading", { level: 1, name });

async function fillSignIn(login: string, password: string) {
  await heading("Panelga kirish");
  if (login) await userEvent.type(screen.getByLabelText("Login"), login);
  if (password) await userEvent.type(screen.getByLabelText("Parol"), password);
  await userEvent.click(screen.getByRole("button", { name: "Kirish" }));
}

describe("sign-in", () => {
  test("a visitor signs in and lands on the page of the link", async () => {
    const address = open("/voronka?period=today");
    await heading("Panelga kirish");
    expect(address()).toBe("/kirish");

    server["/api/auth/login"] = () => session("rahbar");
    await fillSignIn("botir", "namuna-parol");
    expect(await heading("Voronka")).toBeInTheDocument();
    expect(address()).toBe("/voronka?period=today");
  });

  test("an open session needs no password", async () => {
    server["/api/auth/refresh"] = () => session("rahbar");
    const address = open("/kirish");
    expect(await heading("Bosh sahifa")).toBeInTheDocument();
    expect(address()).toBe("/");
  });

  test("empty fields are pointed out without asking the server", async () => {
    server["/api/auth/login"] = vi.fn(() => refusal(401, "login_failed"));
    open("/kirish");
    await fillSignIn("", "");
    expect(screen.getByLabelText("Login")).toHaveAccessibleDescription("Loginni kiriting.");
    expect(screen.getByLabelText("Parol")).toHaveAccessibleDescription("Parolni kiriting.");
    expect(server["/api/auth/login"]).not.toHaveBeenCalled();
  });

  test("a wrong password is explained and can be corrected", async () => {
    server["/api/auth/login"] = () => refusal(401, "login_failed");
    open("/kirish");
    await fillSignIn("botir", "xato");
    expect(await screen.findByRole("alert")).toHaveTextContent("Login yoki parol noto'g'ri.");
    expect(screen.getByRole("button", { name: "Kirish" })).toBeEnabled();
    expect(screen.getByLabelText("Login")).toHaveValue("botir");
  });

  test("after too many attempts the button counts down the waiting time", async () => {
    server["/api/auth/login"] = () => refusal(429, "too_many_attempts", { retry_after_seconds: 65 });
    open("/kirish");
    await fillSignIn("botir", "xato");
    expect(await screen.findByRole("button", { name: "1 daqiqa 5 soniya kuting" })).toBeDisabled();
    expect(screen.getByRole("alert")).toHaveTextContent("Juda ko'p urinish bo'ldi.");
  });

  test("when the server does not answer, it can be asked again", async () => {
    server["/api/auth/refresh"] = () => Promise.reject(new TypeError("Failed to fetch"));
    open("/");
    expect(await screen.findByRole("alert")).toHaveTextContent("Server javob bermadi.");
    server["/api/auth/refresh"] = () => session("rahbar");
    await userEvent.click(screen.getByRole("button", { name: "Qayta urinish" }));
    expect(await heading("Bosh sahifa")).toBeInTheDocument();
  });
});

describe("session", () => {
  test("an expired session leads to sign-in, says why and comes back to the same page", async () => {
    server["/api/auth/refresh"] = () => session("rahbar");
    const address = open("/lidlar?period=30d");
    await heading("Lidlar");

    // Any call can be the one that finds out.
    server["/api/auth/refresh"] = () => refusal(401, "not_authenticated");
    server["/api/leads"] = () => refusal(401, "not_authenticated");
    await act(() => api.get("/api/leads").catch(() => undefined));
    await heading("Panelga kirish");
    expect(screen.getByRole("status")).toHaveTextContent("Sessiya muddati tugadi. Qaytadan kiring.");

    server["/api/auth/login"] = () => session("rahbar");
    await fillSignIn("botir", "namuna-parol");
    await heading("Lidlar");
    expect(address()).toBe("/lidlar?period=30d");
  });

  test("signing out leads to sign-in without a way back into the old page", async () => {
    server["/api/auth/refresh"] = () => session("rahbar");
    server["/api/auth/logout"] = () => new Response(null, { status: 204 });
    const address = open("/lidlar");
    await heading("Lidlar");
    await userEvent.click(screen.getAllByRole("button", { name: "Profil: Namunaev Botir" })[0] as HTMLElement);
    await userEvent.click(screen.getByRole("button", { name: "Chiqish" }));
    await heading("Panelga kirish");

    server["/api/auth/login"] = () => session("operator");
    await fillSignIn("operator", "namuna-parol");
    await heading("Bosh sahifa");
    expect(address()).toBe("/");
  });

  test("signing out in one tab ends the session in the others", async () => {
    server["/api/auth/refresh"] = () => session("admin");
    open("/lidlar");
    await heading("Lidlar");
    act(() => void window.dispatchEvent(new StorageEvent("storage", { key: "tta-signed-out", newValue: "1" })));
    await heading("Panelga kirish");
  });

  test("somebody else's session, renewed in this tab, does not see what was loaded before", async () => {
    server["/api/auth/refresh"] = () => session("admin");
    const router = createMemoryRouter(routes, { initialEntries: ["/lidlar"] });
    const queryClient = createQueryClient();
    render(<App queryClient={queryClient} router={router} />);
    await heading("Lidlar");
    queryClient.setQueryData(["/api/leads"], "phones for the administrator");

    server["/api/auth/refresh"] = () => Response.json({ access_token: "token", expires_in: 900, user: { ...sampleUser("operator"), id: 2 } });
    server["/api/other"] = () => refusal(401, "not_authenticated");
    await act(() => api.get("/api/other").catch(() => undefined));
    expect(queryClient.getQueryData(["/api/leads"])).toBeUndefined();
  });

  test("nothing that was loaded outlives a sign-out or a sign-in", async () => {
    server["/api/auth/refresh"] = () => session("admin");
    server["/api/auth/logout"] = () => new Response(null, { status: 204 });
    server["/api/auth/login"] = () => session("operator");
    const queryClient = createQueryClient();
    render(<App queryClient={queryClient} router={createMemoryRouter(routes, { initialEntries: ["/"] })} />);
    await heading("Bosh sahifa");
    queryClient.setQueryData(["/api/leads"], "phones for the administrator");
    await userEvent.click(screen.getAllByRole("button", { name: "Profil: Namunaev Botir" })[0] as HTMLElement);
    await userEvent.click(screen.getByRole("button", { name: "Chiqish" }));
    await heading("Panelga kirish");
    expect(queryClient.getQueryData(["/api/leads"])).toBeUndefined();

    // A call that was still on its way at the sign-out may bring its answer afterwards.
    queryClient.setQueryData(["/api/leads"], "phones for the administrator");
    await fillSignIn("operator", "namuna-parol");
    await heading("Bosh sahifa");
    expect(queryClient.getQueryData(["/api/leads"])).toBeUndefined();
  });

  test("a failed sign-out is not passed off as a success", async () => {
    server["/api/auth/refresh"] = () => session("rahbar");
    server["/api/auth/logout"] = () => Promise.reject(new TypeError("Failed to fetch"));
    open("/");
    await heading("Bosh sahifa");
    await userEvent.click(screen.getAllByRole("button", { name: "Profil: Namunaev Botir" })[0] as HTMLElement);
    await userEvent.click(screen.getByRole("button", { name: "Chiqish" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Chiqib bo'lmadi");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Bosh sahifa");
  });
});

describe("roles", () => {
  const EVERYDAY = ["Bosh sahifa", "Lidlar", "Operatorlar"];
  const MANAGER = [...EVERYDAY, "Voronka", "Vaucher solishtirish", "Guruhlar va davomat", "Tabel", "Reklama", "Hisobotlar"];

  test.each<[User["role"], string[]]>([
    ["operator", EVERYDAY],
    ["rahbar", MANAGER],
    ["admin", [...MANAGER, "Import", "Sozlamalar"]],
  ])("menu of %s", async (role, titles) => {
    server["/api/auth/refresh"] = () => session(role);
    open("/");
    await heading("Bosh sahifa");
    const [sidebar] = screen.getAllByRole("navigation", { name: "Asosiy menyu" });
    expect(within(sidebar as HTMLElement).getAllByRole("link").map((link) => link.textContent)).toEqual(titles);
  });

  test.each<[User["role"], string]>([
    ["operator", "/voronka"],
    ["operator", "/hisobotlar"],
    ["rahbar", "/import"],
    ["rahbar", "/sozlamalar"],
  ])("%s who opens %s by its address gets an explanation", async (role, path) => {
    server["/api/auth/refresh"] = () => session(role);
    open(path);
    expect(await heading("Bu sahifaga ruxsat yo'q")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Bosh sahifaga qaytish" })).toHaveAttribute("href", "/");
  });

  test("an unknown address gets a page of its own", async () => {
    server["/api/auth/refresh"] = () => session("operator");
    open("/yoq-sahifa");
    expect(await heading("Sahifa topilmadi")).toBeInTheDocument();
  });
});
