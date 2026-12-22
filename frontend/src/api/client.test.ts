import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { changePassword, restoreSession, signIn, signOut, type User } from "./auth";
import {
  api,
  downloadFile,
  fileNameFrom,
  onSessionChange,
  renewSession,
  setAccessToken,
  uploadForm,
} from "./client";
import { ApiError, errorText, parseError } from "./errors";

const user: User = { id: 1, full_name: "Namunaev Botir", login: "botir", role: "admin", operator_id: null, permissions: [] };
const session = (token: string) => Response.json({ access_token: token, expires_in: 900, user });
const refusal = (status: number, code: string, params = {}) => Response.json({ detail: { code, params } }, { status });

/** The server of a test: gets the path and the token of each call. */
type Handler = (path: string, token: string | null, init: RequestInit) => Response | Promise<Response>;

const calls: string[] = [];

function serve(handler: Handler) {
  vi.stubGlobal("fetch", (path: string, init: RequestInit) => {
    const token = new Headers(init.headers).get("Authorization")?.replace("Bearer ", "") ?? null;
    calls.push(`${init.method ?? "GET"} ${path} ${token ?? "-"}`);
    return Promise.resolve().then(() => handler(path, token, init));
  });
}

/** A server that accepts the connection and then stays silent; like the browser it lets go when the call is stopped. */
const neverAnswers: Handler = (_, __, { signal }) =>
  new Promise((_, reject) => {
    const stop = () => reject(new DOMException("aborted", "AbortError"));
    if (signal?.aborted) stop();
    signal?.addEventListener("abort", stop);
  });

const onSession = vi.fn<(session: User | ApiError) => void>();

beforeEach(() => {
  calls.length = 0;
  setAccessToken("old");
  onSessionChange(onSession);
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  onSession.mockClear();
});

describe("calls", () => {
  test("send the token and JSON, and return the parsed answer", async () => {
    serve((_, __, init) => Response.json({ echo: init.body }));
    expect(await api.post<unknown>("/api/things", { name: "Massaj" })).toEqual({ echo: '{"name":"Massaj"}' });
    expect(calls).toEqual(["POST /api/things old"]);
  });

  test("an answer without content gives undefined", async () => {
    serve(() => new Response(null, { status: 204 }));
    expect(await api.delete<unknown>("/api/things/1")).toBeUndefined();
  });

  test("a connection that breaks is an ApiError, also in the middle of the answer", async () => {
    serve(() => Promise.reject(new TypeError("Failed to fetch")));
    await expect(api.get("/api/meta")).rejects.toEqual(new ApiError(0, "network"));

    const halfAnAnswer = new ReadableStream({
      start(stream) {
        stream.enqueue(new TextEncoder().encode('{"courses":['));
        stream.error(new TypeError("network error"));
      },
    });
    serve(() => new Response(halfAnAnswer));
    await expect(api.get("/api/meta")).rejects.toEqual(new ApiError(0, "network"));
  });

  test("a cancelled call stays an AbortError", async () => {
    serve(neverAnswers);
    const controller = new AbortController();
    const call = api.get("/api/meta", controller.signal);
    controller.abort();
    await expect(call).rejects.toHaveProperty("name", "AbortError");
  });

  test.each([
    ["reading", 30_000, () => api.get("/api/meta")],
    ["renewing the session", 30_000, () => renewSession()],
    ["signing in", 30_000, () => signIn("botir", "namuna-parol")],
    ["making a document", 120_000, () => api.post("/api/reports", {})],
    ["downloading it", 300_000, () => downloadFile("/api/reports/1/file", "hisobot.xlsx")],
  ])("%s gives up after %d ms when the server stays silent", async (_, limit, start) => {
    vi.useFakeTimers();
    serve(neverAnswers);
    const outcome = vi.fn();
    start().then(outcome, outcome);
    await vi.advanceTimersByTimeAsync(limit - 1);
    expect(outcome).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);
    expect(outcome).toHaveBeenCalledExactlyOnceWith(new ApiError(0, "timeout"));
    expect(vi.getTimerCount()).toBe(0);
  });

  test("a quick answer leaves no timer behind", async () => {
    vi.useFakeTimers();
    serve(() => Response.json({}));
    await api.get("/api/meta");
    expect(vi.getTimerCount()).toBe(0);
  });
});

describe("expired token", () => {
  test("is renewed once for calls made together, then every call is repeated", async () => {
    serve((path, token) => {
      if (path === "/api/auth/refresh") return session("new");
      return token === "new" ? Response.json(path) : refusal(401, "not_authenticated");
    });
    expect(await Promise.all([api.get("/api/a"), api.get("/api/b"), api.get("/api/c")])).toEqual([
      "/api/a",
      "/api/b",
      "/api/c",
    ]);
    expect(calls.filter((call) => call.includes("refresh"))).toEqual(["POST /api/auth/refresh -"]);
    expect(calls).toHaveLength(7);
    expect(onSession).toHaveBeenCalledExactlyOnceWith(user);
  });

  test("a slow call that failed with the old token uses the token renewed meanwhile", async () => {
    let releaseSlow = () => {};
    const slow = new Promise<void>((resolve) => (releaseSlow = resolve));
    serve(async (path, token) => {
      if (path === "/api/auth/refresh") return session("new");
      if (token === "new") return Response.json(path);
      if (path === "/api/slow") await slow;
      return refusal(401, "not_authenticated");
    });
    const slowCall = api.get("/api/slow");
    await api.get("/api/quick");
    releaseSlow();
    expect(await slowCall).toBe("/api/slow");
    expect(calls.filter((call) => call.includes("refresh"))).toHaveLength(1);
  });

  test("ends the session when the server refuses to renew it", async () => {
    serve(() => refusal(401, "not_authenticated"));
    await expect(api.get("/api/meta")).rejects.toEqual(new ApiError(401, "session_expired"));
    expect(onSession).toHaveBeenCalledExactlyOnceWith(new ApiError(401, "not_authenticated"));
  });

  test("keeps the session when renewing fails for want of a connection", async () => {
    serve((path) => {
      if (path === "/api/auth/refresh") throw new TypeError("Failed to fetch");
      return refusal(401, "not_authenticated");
    });
    await expect(api.get("/api/meta")).rejects.toEqual(new ApiError(0, "network"));
    expect(onSession).not.toHaveBeenCalled();
  });

  test("a second refusal after a fresh token is reported as it is, without a loop", async () => {
    serve((path) => (path === "/api/auth/refresh" ? session("new") : refusal(401, "not_authenticated")));
    await expect(api.get("/api/meta")).rejects.toEqual(new ApiError(401, "not_authenticated"));
    expect(calls).toHaveLength(3);
    expect(onSession).toHaveBeenCalledExactlyOnceWith(user);
  });
});

describe("session", () => {
  test("sign-in keeps the token for the next call; a wrong password does not touch the session", async () => {
    serve((path) => (path === "/api/auth/login" ? session("fresh") : Response.json({})));
    expect(await signIn("botir", "namuna-parol")).toEqual(user);
    await api.get("/api/meta");
    expect(calls.at(-1)).toBe("GET /api/meta fresh");

    calls.length = 0;
    serve(() => refusal(401, "login_failed"));
    await expect(signIn("botir", "xato")).rejects.toEqual(new ApiError(401, "login_failed"));
    expect(calls).toHaveLength(1);
    expect(onSession).not.toHaveBeenCalled();
  });

  test("opening the panel: a session, no session, no answer", async () => {
    serve(() => session("new"));
    expect(await restoreSession()).toEqual(user);
    serve(() => refusal(401, "not_authenticated"));
    expect(await restoreSession()).toBeNull();
    serve(() => refusal(503, "maintenance"));
    await expect(restoreSession()).rejects.toHaveProperty("status", 503);
  });

  test("a password change fetches a new token at once; signing out forgets it", async () => {
    serve((path) => (path === "/api/auth/refresh" ? session("new") : new Response(null, { status: 204 })));
    await changePassword("eski-parol", "yangi-parol");
    await signOut();
    await api.get("/api/meta");
    expect(calls).toEqual([
      "POST /api/auth/password old",
      "POST /api/auth/refresh -",
      "POST /api/auth/logout new",
      "GET /api/meta -",
    ]);
  });
});

describe("files", () => {
  test.each([
    ['attachment; filename="tabel.docx"', "tabel.docx"],
    ["attachment; filename=tabel.docx", "tabel.docx"],
    ["attachment; filename=\"tabel.docx\"; filename*=UTF-8''Tabel%20Mirzo%20Ulug%27bek.docx", "Tabel Mirzo Ulug'bek.docx"],
    ["attachment; filename=\"tabel.docx\"; filename*=UTF-8''%E0%A4%A", "tabel.docx"],
    ["attachment", null],
    [null, null],
  ])("name in %j is %j", (header, name) => {
    expect(fileNameFrom(header)).toBe(name);
  });

  test("a download is saved under the name given by the server", async () => {
    const saved: string[] = [];
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      saved.push(`${this.download} ${this.href}`);
    });
    URL.createObjectURL = () => "blob:report";
    const named = { "Content-Disposition": 'attachment; filename="hafta.xlsx"' };

    serve(() => new Response("…", { headers: named }));
    await downloadFile("/api/reports/weekly", "hisobot.xlsx");
    serve(() => new Response("…"));
    await downloadFile("/api/reports/weekly", "hisobot.xlsx");
    expect(saved).toEqual(["hafta.xlsx blob:report", "hisobot.xlsx blob:report"]);

    serve(() => refusal(403, "forbidden"));
    await expect(downloadFile("/api/reports/weekly", "hisobot.xlsx")).rejects.toEqual(new ApiError(403, "forbidden"));
    expect(saved).toHaveLength(2);
  });

  test("an upload reports progress and renews an expired token too", async () => {
    const tokens: (string | null)[] = [];
    class FakeXhr {
      upload: { onprogress?: (event: Partial<ProgressEvent>) => void } = {};
      onload = () => {};
      status = 0;
      responseText = "";
      private token: string | null = null;
      open() {}
      setRequestHeader(name: string, value: string) {
        if (name === "Authorization") this.token = value;
      }
      send() {
        tokens.push(this.token);
        this.upload.onprogress?.({ lengthComputable: true, loaded: 5, total: 10 });
        this.status = this.token === "Bearer new" ? 201 : 401;
        this.responseText = this.status === 201 ? '{"id":7}' : "";
        this.onload();
      }
    }
    vi.stubGlobal("XMLHttpRequest", FakeXhr);
    serve(() => session("new"));
    const onProgress = vi.fn();
    expect(await uploadForm("/api/imports", new FormData(), { onProgress })).toEqual({ id: 7 });
    expect(tokens).toEqual(["Bearer old", "Bearer new"]);
    expect(onProgress).toHaveBeenCalledWith(0.5);
  });
});

describe("errors", () => {
  test("reads the code and parameters of the server", () => {
    const body = '{"detail":{"code":"password_too_short","params":{"min_length":8}}}';
    const error = parseError(400, body);
    expect(error).toEqual(new ApiError(400, "password_too_short", { min_length: 8 }));
    expect(errorText(error)).toBe("Yangi parol kamida 8 ta belgidan iborat bo'lsin.");
  });

  test.each([
    [502, "<html>Bad gateway</html>", "Serverda xatolik yuz berdi. Birozdan keyin qayta urinib ko'ring."],
    [422, '{"detail":[{"loc":["body"],"msg":"Field required"}]}', "Kiritilgan ma'lumotda xato bor."],
    [403, '{"detail":"Forbidden"}', "Bu amal uchun ruxsatingiz yo'q."],
    [404, '{"detail":{"code":"batch_not_found","params":{}}}', "So'ralgan ma'lumot topilmadi."],
    [418, "", "Kutilmagan xatolik yuz berdi."],
  ])("a %d answer without a known code still gets a text", (status, body, text) => {
    expect(errorText(parseError(status, body))).toBe(text);
  });

  test("a mistake in our own code is not blamed on the server", () => {
    expect(errorText(new TypeError("x is undefined"))).toBe("Kutilmagan xatolik yuz berdi.");
  });
});
