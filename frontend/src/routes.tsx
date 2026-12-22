import type { ComponentType } from "react";
import type { RouteObject } from "react-router-dom";
import { RequireAuth } from "./components/auth/RequireAuth";
import { RequirePermission } from "./components/auth/RequirePermission";
import { NAVIGATION } from "./components/layout/navigation";
import { RouteError } from "./components/layout/RouteError";
import { Splash } from "./components/layout/Splash";
import { SETTINGS_PAGES } from "./pages/settings/pages";

/** Route properties of a page whose code is loaded when it is first opened. */
const page = (load: () => Promise<{ default: ComponentType }>): Pick<RouteObject, "lazy" | "hydrateFallbackElement"> => ({
  lazy: async () => ({ Component: (await load()).default }),
  hydrateFallbackElement: <Splash />,
});

/** Pages that a page of the menu leads to, such as one lead; they are open to the same people. */
const DETAILS: Readonly<Record<string, RouteObject[]>> = {
  "/lidlar": [{ path: ":id", ...page(() => import("./pages/leads/LeadPage")) }],
  "/operatorlar": [{ path: ":id", ...page(() => import("./pages/operators/OperatorPage")) }],
  "/guruhlar": [{ path: ":id", ...page(() => import("./pages/groups/GroupPage")) }],
  "/import": [{ path: ":id", ...page(() => import("./pages/import/BatchPage")) }],
  "/sozlamalar": SETTINGS_PAGES.map(({ path, anyOf, load }) => ({
    path,
    element: <RequirePermission anyOf={anyOf} />,
    children: [{ index: true, ...page(load) }],
  })),
};

export const routes: RouteObject[] = [
  { path: "/kirish", errorElement: <RouteError />, ...page(() => import("./pages/SignInPage")) },
  {
    element: <RequireAuth />,
    errorElement: <RouteError />,
    children: [
      ...NAVIGATION.map(({ path, anyOf, load }) => ({
        path,
        element: <RequirePermission anyOf={anyOf} />,
        errorElement: <RouteError inShell />,
        children: [{ index: true, ...page(load) }, ...(DETAILS[path] ?? [])],
      })),
      { path: "*", ...page(() => import("./pages/NotFoundPage")) },
    ],
  },
  // All components on one page, to look at them while developing. Not part of a production build.
  ...(import.meta.env.DEV ? [{ path: "/dev/ui", ...page(() => import("./pages/dev/GalleryPage")) }] : []),
];
