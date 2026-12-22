import { useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useCallback, useEffect, useMemo, useState } from "react";
import * as authApi from "@/api/auth";
import { onSessionChange } from "@/api/client";
import { ApiError } from "@/api/errors";
import { type Auth, AuthContext, type AuthState } from "@/hooks/useAuth";

/** Knows who is signed in. Everything about tokens stays in src/api/client.ts. */
export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [state, setState] = useState<AuthState>({ status: "checking" });

  const restore = useCallback(() => {
    authApi.restoreSession().then(
      (user) => setState(user ? { status: "signed-in", user } : { status: "signed-out", reason: "no-session" }),
      (error: unknown) => setState({ status: "unreachable", error }),
    );
  }, []);

  useEffect(() => {
    onSessionChange((user) => setState(user ? { status: "signed-in", user } : { status: "signed-out", reason: "expired" }));
    restore();
  }, [restore]);

  const signIn = useCallback(
    async (login: string, password: string) => {
      const user = await authApi.signIn(login, password);
      // The next person at this device must not see figures loaded for the previous one.
      queryClient.clear();
      setState({ status: "signed-in", user });
    },
    [queryClient],
  );

  const signOut = useCallback(async () => {
    try {
      await authApi.signOut();
    } catch (error) {
      // The session had already ended: that is what the user wanted.
      if (!(error instanceof ApiError && error.status === 401)) throw error;
    }
    queryClient.clear();
    setState({ status: "signed-out", reason: "left" });
  }, [queryClient]);

  const retry = useCallback(() => {
    setState({ status: "checking" });
    restore();
  }, [restore]);

  const auth = useMemo<Auth>(() => ({ state, signIn, signOut, retry }), [state, signIn, signOut, retry]);
  return <AuthContext.Provider value={auth}>{children}</AuthContext.Provider>;
}
