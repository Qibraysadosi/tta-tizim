import { Navigate, useLocation } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { FullScreen } from "@/components/layout/FullScreen";
import { Splash } from "@/components/layout/Splash";
import { ErrorState } from "@/components/ui/states";
import { useAuth } from "@/hooks/useAuth";
import { TelegramGate } from "./TelegramGate";

/** What sign-in needs to know: where to return and why the user has to sign in. */
export interface SignInState {
  from?: string;
  isExpired?: boolean;
}

/** Shows the panel to a signed-in user and sends everybody else to the sign-in page. */
export function RequireAuth() {
  const { state, retry } = useAuth();
  const { pathname, search } = useLocation();

  switch (state.status) {
    case "signed-in":
      return <AppShell />;
    case "unreachable":
      return (
        <FullScreen>
          <ErrorState error={state.error} onRetry={retry} />
        </FullScreen>
      );
    case "checking":
      return <Splash />;
    case "at-telegram-gate":
      return <TelegramGate error={state.error} onRetry={retry} />;
    case "signed-out": {
      const next: SignInState =
        state.reason === "left" ? {} : { from: pathname + search, isExpired: state.reason === "expired" };
      return <Navigate to="/kirish" replace state={next} />;
    }
  }
}
