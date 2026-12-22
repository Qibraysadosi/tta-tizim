/** Helpers for component tests: the providers a component expects, with a signed-in user and a router. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { vi } from "vitest";
import type { Permission, User } from "@/api/auth";
import { AuthContext } from "@/hooks/useAuth";

const OPERATOR: Permission[] = ["overview:view", "own:view"];
const RAHBAR: Permission[] = [...OPERATOR, "all:view", "phones:view", "export"];

/** Same table as in backend/app/core/permissions.py. */
const PERMISSIONS: Record<User["role"], Permission[]> = {
  operator: OPERATOR,
  rahbar: RAHBAR,
  admin: [...RAHBAR, "import", "settings:manage", "users:manage", "tokens:manage"],
};

export function sampleUser(role: User["role"]): User {
  return {
    id: 1,
    full_name: "Namunaev Botir",
    login: "botir",
    role,
    operator_id: role === "operator" ? 3 : null,
    permissions: PERMISSIONS[role],
  };
}

interface Options {
  /** Address the test starts at. */
  at?: string;
  role?: User["role"];
  /** Answers that are already in the cache, by API path. */
  data?: Readonly<Record<string, unknown>>;
}

/** Renders inside a router and gives it back, to read the address: `router.state.location.search`. */
export function renderApp(ui: ReactNode, { at = "/", role = "rahbar", data = {} }: Options = {}) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } });
  for (const [path, answer] of Object.entries(data)) queryClient.setQueryData([path], answer);

  const auth = {
    state: { status: "signed-in", user: sampleUser(role) },
    signIn: vi.fn(),
    signOut: vi.fn(),
    retry: vi.fn(),
  } as const;

  const router = createMemoryRouter([{ path: "*", element: ui }], { initialEntries: [at] });
  const view = render(
    <QueryClientProvider client={queryClient}>
      <AuthContext.Provider value={auth}>
        <RouterProvider router={router} />
      </AuthContext.Provider>
    </QueryClientProvider>,
  );
  return { ...view, router, auth };
}

/** Switches `window.matchMedia` to the wide layout; vitest restores it after the test (`restoreMocks`). */
export function showWideLayout() {
  vi.spyOn(window, "matchMedia").mockImplementation(
    (query) =>
      Object.assign(new EventTarget(), { matches: query.includes("min-width"), media: query, onchange: null }) as
        unknown as MediaQueryList,
  );
}
