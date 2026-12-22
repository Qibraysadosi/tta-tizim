import { useCallback, useEffect, useRef } from "react";
import { type Blocker, type BlockerFunction, useBlocker } from "react-router-dom";

interface LeaveGuard {
  /** `blocked` while the user has asked to leave; `<LeaveDialog>` asks whether they mean it. */
  blocker: Blocker;
  /** Lets the page itself go on at once, for example after everything has been saved. */
  release: () => void;
}

interface LeaveGuardOptions {
  /**
   * Also asks when only the parameters of the address change: for a form in a window that has an address of its own,
   * where "back" closes the window.
   */
  withinPage?: boolean;
}

/**
 * Keeps the user from losing unsaved work or a running upload: leaving the page asks first, and closing the tab
 * makes the browser ask. Changes of the address within the same page (filters, a search text) do not ask by default.
 */
export function useLeaveGuard(isActive: boolean, { withinPage = false }: LeaveGuardOptions = {}): LeaveGuard {
  const active = useRef(isActive);
  useEffect(() => {
    active.current = isActive;
  }, [isActive]);

  useEffect(() => {
    if (!isActive) return;
    const warn = (event: BeforeUnloadEvent) => {
      if (active.current) event.preventDefault();
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [isActive]);

  const blocker = useBlocker(
    useCallback<BlockerFunction>(
      ({ currentLocation, nextLocation }) =>
        active.current && (withinPage || currentLocation.pathname !== nextLocation.pathname),
      [withinPage],
    ),
  );

  const release = useCallback(() => {
    active.current = false;
  }, []);
  return { blocker, release };
}
