import { createContext, useCallback, useContext } from "react";
import type { Permission, User } from "@/api/auth";
import type { ApiError } from "@/api/errors";

export type AuthState =
  /** The panel has just been opened and asks the server who we are. */
  | { status: "checking" }
  /** The server did not answer, so it is not known whether there is a session. */
  | { status: "unreachable"; error: unknown }
  | { status: "signed-out"; reason: "no-session" | "expired" | "left" }
  /** Telegram has opened the panel, but nobody is signed in: <TelegramGate> explains why and offers a way in. */
  | { status: "at-telegram-gate"; error: ApiError }
  | { status: "signed-in"; user: User };

export interface Auth {
  state: AuthState;
  signIn: (login: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  /** Asks the server again after "unreachable", or for the user of Telegram. */
  retry: () => void;
}

export const AuthContext = createContext<Auth | null>(null);

export function useAuth(): Auth {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error("useAuth must be used inside <AuthProvider>");
  return auth;
}

/** The signed-in user. Only for components shown after sign-in. */
export function useUser(): User {
  const { state } = useAuth();
  if (state.status !== "signed-in") throw new Error("useUser must be used behind <RequireAuth>");
  return state.user;
}

/** `can("export")`: true when the user has at least one of the given permissions. */
export function useCan(): (...anyOf: Permission[]) => boolean {
  const { state } = useAuth();
  const user = state.status === "signed-in" ? state.user : null;
  return useCallback((...anyOf) => anyOf.some((permission) => user?.permissions.includes(permission)), [user]);
}
