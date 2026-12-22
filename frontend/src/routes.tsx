import type { ComponentType } from "react";
import type { RouteObject } from "react-router-dom";
import { RequireAuth } from "./components/auth/RequireAuth";
import { RequirePermission } from "./components/auth/RequirePermission";
import { NAVIGATION } from "./components/layout/navigation";
import { RouteError } from "./components/layout/RouteError";
import { Splash } from "./components/layout/Splash";

/** Route properties of a page whose code is loaded when it is first opened. */
const page = (load: () => Promise<{ default: ComponentType }>): Pick<RouteObject, "lazy" | "hydrateFallbackElement"> => ({
  lazy: async () => ({ Component: (await load()).default }),
  hydrateFallbackElement: <Splash />,
});

export const routes: RouteObject[] = [
  { path: "/kirish", errorElement: <RouteError />, ...page(() => import("./pages/SignInPage")) },
  {
    element: <RequireAuth />,
    errorElement: <RouteError />,
    children: [
      // A detail page (a lead, a group) becomes one more child here: { path: ":id", ...page(…) }.
      ...NAVIGATION.map(({ path, anyOf, load }) => ({
        path,
        element: <RequirePermission anyOf={anyOf} />,
        errorElement: <RouteError inShell />,
        children: [{ index: true, ...page(load) }],
      })),
      { path: "*", ...page(() => import("./pages/NotFoundPage")) },
    ],
  },
  // All components on one page, to look at them while developing. Not part of a production build.
  ...(import.meta.env.DEV ? [{ path: "/dev/ui", ...page(() => import("./pages/dev/GalleryPage")) }] : []),
];
