/**
 * The only module that talks to the server.
 *
 * The access token lives in memory: a script injected into the page cannot find it in storage, and closing the
 * tab forgets it. A new one is obtained with the HttpOnly refresh cookie, or inside Telegram with the data it has
 * opened the panel with. When a call answers 401 the token is renewed once and the call is repeated, so pages never
 * deal with expired sessions.
 */
import { initData, sessionSource } from "@/lib/telegram";
import type { Session, User } from "./auth";
import { ApiError, parseError } from "./errors";

const REFRESH_PATH = "/api/auth/refresh";
const TELEGRAM_PATH = "/api/auth/telegram";
const LOGIN_PATH = "/api/auth/login";

/**
 * How long to wait for a whole answer, in ms. A server that accepts the connection but stays silent would otherwise
 * leave the panel waiting for ever. Reading and signing in are quick, a new document takes its time, a file has to come
 * through a slow line. An upload has no limit: its progress is on the screen.
 */
const TIME_LIMIT = { quick: 30_000, write: 120_000, file: 300_000 };

let accessToken: string | null = null;
let renewal: Promise<Session> | null = null;
let sessionHandler: SessionHandler = () => undefined;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

/** Gets the user after every renewal (the role may have been changed meanwhile), and the refusal that ends a session. */
type SessionHandler = (session: User | ApiError) => void;

/** Registers who is told about the session. */
export function onSessionChange(handler: SessionHandler): void {
  sessionHandler = handler;
}

/** Fetches a new access token. Calls made at the same time share one request. */
export function renewSession(): Promise<Session> {
  renewal ??= requestRenewal().finally(() => {
    renewal = null;
  });
  return renewal;
}

async function requestRenewal(): Promise<Session> {
  const answer = await (sessionSource() === "cookie" ? exchangeCookie() : signInWithTelegram());
  if (!isSuccess(answer.status)) throw parseError(answer.status, await answer.body.text());
  const session = JSON.parse(await answer.body.text()) as Session;
  accessToken = session.access_token;
  sessionHandler(session.user);
  return session;
}

/** The browser sends the cookie by itself. */
const exchangeCookie = () => exchange(REFRESH_PATH, { method: "POST", timeLimit: TIME_LIMIT.quick });

/**
 * The Mini App has no cookie, the frame of Telegram Web would drop it. It signs in again with the same data as before; the
 * expired token tells the server that this is still the same session.
 */
function signInWithTelegram(): Promise<Answer> {
  if (sessionSource() === "none") throw new ApiError(0, "telegram_left");
  if (!initData) throw new ApiError(0, "telegram_data_missing");
  return exchange(TELEGRAM_PATH, {
    method: "POST",
    timeLimit: TIME_LIMIT.quick,
    body: JSON.stringify({ init_data: initData }),
    headers: { "Content-Type": "application/json", ...authorization(accessToken) },
  });
}

interface Answer {
  status: number;
  headers: Headers;
  body: Blob;
}

interface Call extends Omit<RequestInit, "headers" | "signal"> {
  headers?: Record<string, string>;
  /** Cancels the call. */
  signal?: AbortSignal | undefined;
  timeLimit: number;
}

const isSuccess = (status: number) => status >= 200 && status < 300;

/**
 * One call with its answer read to the end. A connection that breaks, also in the middle of the answer, is ApiError
 * "network", and too long a wait is "timeout"; a call that was cancelled stays an AbortError.
 *
 * With a timer of its own, because browsers before 2022 do not have `AbortSignal.timeout`.
 */
async function exchange(path: string, { signal, timeLimit, ...init }: Call): Promise<Answer> {
  const controller = new AbortController();
  const stop = () => controller.abort();
  const timer = setTimeout(stop, timeLimit);
  signal?.addEventListener("abort", stop);
  if (signal?.aborted) stop();
  try {
    const response = await fetch(path, { credentials: "same-origin", ...init, signal: controller.signal });
    return { status: response.status, headers: response.headers, body: await response.blob() };
  } catch {
    if (signal?.aborted) throw new DOMException("The call was cancelled", "AbortError");
    throw new ApiError(0, controller.signal.aborted ? "timeout" : "network");
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", stop);
  }
}

/** There will be no session, however often one asks: the cookie has expired, the Telegram account is not linked … */
const isRefusal = (error: unknown): error is ApiError =>
  error instanceof ApiError && (error.status === 401 || error.code.startsWith("telegram_"));

/** Runs `attempt` with the current token; on 401 renews the token and runs it once more. */
async function withSession<Reply extends { status: number }>(
  path: string,
  attempt: (token: string | null) => Promise<Reply>,
): Promise<Reply> {
  const token = accessToken;
  const answer = await attempt(token);
  if (answer.status !== 401 || path === LOGIN_PATH) return answer;
  // Another call may have renewed the token while this one was on its way.
  if (accessToken === token) {
    try {
      await renewSession();
    } catch (error) {
      // Only a refusal ends the session. A lost connection does not: the user stays signed in and can retry.
      if (isRefusal(error)) {
        accessToken = null;
        sessionHandler(error);
        throw new ApiError(401, "session_expired");
      }
      throw error;
    }
  }
  return attempt(accessToken);
}

const authorization = (token: string | null): Record<string, string> =>
  token === null ? {} : { Authorization: `Bearer ${token}` };

async function send(path: string, { headers, ...rest }: Call): Promise<Answer> {
  const answer = await withSession(path, (token) =>
    exchange(path, { ...rest, headers: { Accept: "application/json", ...headers, ...authorization(token) } }),
  );
  if (!isSuccess(answer.status)) throw parseError(answer.status, await answer.body.text());
  return answer;
}

async function call<Result>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<Result> {
  const isQuick = method === "GET" || path.startsWith("/api/auth/");
  const answer = await send(path, {
    method,
    signal,
    timeLimit: isQuick ? TIME_LIMIT.quick : TIME_LIMIT.write,
    ...(body === undefined ? {} : { body: JSON.stringify(body), headers: { "Content-Type": "application/json" } }),
  });
  const text = await answer.body.text();
  return (text ? JSON.parse(text) : undefined) as Result;
}

export const api = {
  get: <Result>(path: string, signal?: AbortSignal) => call<Result>("GET", path, undefined, signal),
  post: <Result = undefined>(path: string, body?: unknown) => call<Result>("POST", path, body),
  put: <Result = undefined>(path: string, body: unknown) => call<Result>("PUT", path, body),
  patch: <Result = undefined>(path: string, body: unknown) => call<Result>("PATCH", path, body),
  delete: <Result = undefined>(path: string) => call<Result>("DELETE", path),
};

/** File name from `Content-Disposition`; the UTF-8 form (`filename*`) wins over the plain one. */
export function fileNameFrom(disposition: string | null): string | null {
  if (!disposition) return null;
  const encoded = /filename\*=UTF-8''([^;]+)/i.exec(disposition)?.[1];
  if (encoded) {
    try {
      return decodeURIComponent(encoded.trim());
    } catch {
      // Broken encoding: use the plain name below.
    }
  }
  return /filename="?([^";]+)"?/i.exec(disposition)?.[1]?.trim() ?? null;
}

/** Downloads a report and hands it to the browser's own "save file" flow. */
export async function downloadFile(path: string, fallbackName: string): Promise<void> {
  const answer = await send(path, { headers: { Accept: "*/*" }, timeLimit: TIME_LIMIT.file });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(answer.body);
  link.download = fileNameFrom(answer.headers.get("Content-Disposition")) ?? fallbackName;
  link.click();
  // Safari starts reading the blob only after the click handler has finished.
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}

interface UploadOptions {
  /** Share of the file already sent, 0..1. */
  onProgress?: (share: number) => void;
  signal?: AbortSignal;
}

/** Sends a form with a file. XMLHttpRequest, because `fetch` cannot report upload progress. */
export async function uploadForm<Result>(path: string, form: FormData, options: UploadOptions = {}): Promise<Result> {
  const answer = await withSession(path, (token) => xhrPost(path, form, token, options));
  if (!isSuccess(answer.status)) throw parseError(answer.status, answer.body);
  return (answer.body ? JSON.parse(answer.body) : undefined) as Result;
}

function xhrPost(
  path: string,
  form: FormData,
  token: string | null,
  { onProgress, signal }: UploadOptions,
): Promise<{ status: number; body: string }> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", path);
    request.setRequestHeader("Accept", "application/json");
    if (token !== null) request.setRequestHeader("Authorization", `Bearer ${token}`);
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress?.(event.loaded / event.total);
    };
    request.onload = () => resolve({ status: request.status, body: request.responseText });
    request.onerror = () => reject(new ApiError(0, "network"));
    request.onabort = () => reject(new DOMException("Upload was cancelled", "AbortError"));
    signal?.addEventListener("abort", () => request.abort(), { once: true });
    request.send(form);
  });
}
