import { sessionSource, setSessionSource } from "@/lib/telegram";
import { api, renewSession, setAccessToken } from "./client";
import { ApiError } from "./errors";

export type Role = "admin" | "rahbar" | "operator";

/** Same names as in backend/app/core/permissions.py. The interface only hides things; the API decides. */
export type Permission =
  | "overview:view"
  | "own:view"
  | "all:view"
  | "phones:view"
  | "export"
  | "import"
  | "settings:manage"
  | "users:manage"
  | "tokens:manage";

export interface User {
  id: number;
  full_name: string;
  login: string;
  role: Role;
  operator_id: number | null;
  permissions: Permission[];
}

export interface Session {
  access_token: string;
  expires_in: number;
  user: User;
}

export async function signIn(login: string, password: string): Promise<User> {
  const session = await api.post<Session>("/api/auth/login", { login, password });
  setAccessToken(session.access_token);
  setSessionSource("cookie");
  return session.user;
}

/**
 * How a session starts when the panel is opened: with the refresh cookie of this browser, or not at all (null). Inside
 * Telegram with the data of the launch (TZ 4.16); why that did not work is an ApiError for <TelegramGate>.
 */
export async function restoreSession(): Promise<User | null> {
  try {
    return (await renewSession()).user;
  } catch (error) {
    if (sessionSource() === "cookie" && error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
}

export async function signOut(): Promise<void> {
  await api.post("/api/auth/logout");
  setAccessToken(null);
}

/** The server ends every other session and replaces our cookie, so a new access token is fetched right away. */
export async function changePassword(current: string, next: string): Promise<void> {
  await api.post("/api/auth/password", { current_password: current, new_password: next });
  await renewSession();
}
