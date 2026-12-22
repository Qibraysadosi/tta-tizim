/**
 * The only module that talks to the server.
 *
 * The access token lives in memory: a script injected into the page cannot find it in storage, and closing the
 * tab forgets it. A new one is obtained with the HttpOnly refresh cookie. When a call answers 401 the token is
 * renewed once and the call is repeated, so pages never deal with expired sessions.
 */
import type { Session, User } from "./auth";
import { ApiError, parseError } from "./errors";

const REFRESH_PATH = "/api/auth/refresh";
const LOGIN_PATH = "/api/auth/login";

let accessToken: string | null = null;
let renewal: Promise<Session> | null = null;
let sessionHandler: (user: User | null) => void = () => undefined;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

/**
 * Registers who is told about the session: the handler gets the user after every renewal (the role may have been
 * changed meanwhile) and null when the session is over.
 */
export function onSessionChange(handler: (user: User | null) => void): void {
  sessionHandler = handler;
}

/** Exchanges the refresh cookie for a new access token. Calls made at the same time share one request. */
export function renewSession(): Promise<Session> {
  renewal ??= requestRenewal().finally(() => {
    renewal = null;
  });
  return renewal;
}

async function requestRenewal(): Promise<Session> {
  const response = await fetchOrFail(REFRESH_PATH, { method: "POST" });
  if (!response.ok) throw parseError(response.status, await response.text());
  const session = (await response.json()) as Session;
  accessToken = session.access_token;
  sessionHandler(session.user);
  return session;
}

/** `fetch` that reports a missing connection as ApiError "network"; a cancelled request stays an AbortError. */
async function fetchOrFail(path: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(path, { credentials: "same-origin", ...init });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "network");
  }
}

/** Runs `attempt` with the current token; on 401 renews the token and runs it once more. */
async function withSession<Answer extends { status: number }>(
  path: string,
  attempt: (token: string | null) => Promise<Answer>,
): Promise<Answer> {
  const token = accessToken;
  const answer = await attempt(token);
  if (answer.status !== 401 || path === LOGIN_PATH) return answer;
  // Another call may have renewed the token while this one was on its way.
  if (accessToken === token) {
    try {
      await renewSession();
    } catch (error) {
      // Only a refusal ends the session. A lost connection does not: the user stays signed in and can retry.
      if (error instanceof ApiError && error.status === 401) {
        accessToken = null;
        sessionHandler(null);
        throw new ApiError(401, "session_expired");
      }
      throw error;
    }
  }
  return attempt(accessToken);
}

const authorization = (token: string | null): Record<string, string> =>
  token === null ? {} : { Authorization: `Bearer ${token}` };

type RequestOptions = Omit<RequestInit, "headers"> & { headers?: Record<string, string> };

async function send(path: string, init: RequestOptions = {}): Promise<Response> {
  const response = await withSession(path, (token) =>
    fetchOrFail(path, { ...init, headers: { Accept: "application/json", ...init.headers, ...authorization(token) } }),
  );
  if (!response.ok) throw parseError(response.status, await response.text());
  return response;
}

async function call<Result>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<Result> {
  const response = await send(path, {
    method,
    signal: signal ?? null,
    ...(body === undefined ? {} : { body: JSON.stringify(body), headers: { "Content-Type": "application/json" } }),
  });
  return (response.status === 204 ? undefined : await response.json()) as Result;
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
  const response = await send(path, { headers: { Accept: "*/*" } });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(await response.blob());
  link.download = fileNameFrom(response.headers.get("Content-Disposition")) ?? fallbackName;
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
  if (answer.status < 200 || answer.status >= 300) throw parseError(answer.status, answer.body);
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
