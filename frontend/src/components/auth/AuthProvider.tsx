import { useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from "react";
import * as authApi from "@/api/auth";
import { onSessionChange, setAccessToken } from "@/api/client";
import { ApiError } from "@/api/errors";
import { type Auth, AuthContext, type AuthState } from "@/hooks/useAuth";
import { watchPreference, writePreference } from "@/lib/storage";
import { sessionSource, setSessionSource } from "@/lib/telegram";
import { isInTelegram } from "@/lib/telegram-bridge";

/** Written when somebody signs out: all windows with this cookie share the session, so each of them has to end it. */
const SIGN_OUT_KEY = "tta-signed-out";

/** Telegram opened the panel, but not for this user. A server that is out of reach is another matter: that may pass. */
const stopsAtGate = (error: unknown): error is ApiError =>
  sessionSource() !== "cookie" &&
  error instanceof ApiError &&
  (error.code.startsWith("telegram_") || (error.status >= 400 && error.status < 500));

/** Knows who is signed in. Everything about tokens stays in src/api/client.ts. */
export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [state, setState] = useState<AuthState>({ status: "checking" });

  /** Whose figures are in the cache. */
  const owner = useRef<string | null>(null);

  // A renewed session may belong to somebody else, who signed in in another tab, or to the same user with another
  // role. Neither may see what was loaded before.
  const renewed = useCallback(
    (user: authApi.User) => {
      const next = `${user.id} ${user.role}`;
      if (owner.current !== null && owner.current !== next) void queryClient.resetQueries();
      owner.current = next;
      setState({ status: "signed-in", user });
    },
    [queryClient],
  );

  const left = useCallback(() => {
    setAccessToken(null);
    setSessionSource("none");
    queryClient.clear();
    owner.current = null;
    setState(
      isInTelegram
        ? { status: "at-telegram-gate", error: new ApiError(0, "telegram_left") }
        : { status: "signed-out", reason: "left" },
    );
  }, [queryClient]);

  const restore = useCallback(() => {
    authApi.restoreSession().then(
      (user) => (user ? renewed(user) : setState({ status: "signed-out", reason: "no-session" })),
      (error: unknown) =>
        setState(stopsAtGate(error) ? { status: "at-telegram-gate", error } : { status: "unreachable", error }),
    );
  }, [renewed]);

  useEffect(() => {
    onSessionChange((session) => {
      if (!(session instanceof ApiError)) renewed(session);
      else if (stopsAtGate(session)) setState({ status: "at-telegram-gate", error: session });
      else setState({ status: "signed-out", reason: "expired" });
    });
    restore();
    return watchPreference(SIGN_OUT_KEY, () => {
      if (sessionSource() === "cookie") left();
    });
  }, [restore, renewed, left]);

  const signIn = useCallback(
    async (login: string, password: string) => {
      const user = await authApi.signIn(login, password);
      // The next person at this device must not see figures loaded for the previous one.
      queryClient.clear();
      owner.current = null;
      renewed(user);
    },
    [queryClient, renewed],
  );

  const signOut = useCallback(async () => {
    const isShared = sessionSource() === "cookie";
    try {
      await authApi.signOut();
    } catch (error) {
      // The session had already ended: that is what the user wanted.
      if (!(error instanceof ApiError && error.status === 401)) throw error;
    }
    if (isShared) writePreference(SIGN_OUT_KEY, String(Date.now()));
    left();
  }, [left]);

  const retry = useCallback(() => {
    if (sessionSource() === "none") setSessionSource("telegram");
    setState({ status: "checking" });
    restore();
  }, [restore]);

  const auth = useMemo<Auth>(() => ({ state, signIn, signOut, retry }), [state, signIn, signOut, retry]);
  return <AuthContext.Provider value={auth}>{children}</AuthContext.Provider>;
}
