import { Outlet, ScrollRestoration, useNavigation } from "react-router-dom";
import { Toaster } from "@/components/ui/Toaster";
import { t } from "@/i18n";
import { BottomNav } from "./BottomNav";
import { Sidebar } from "./Sidebar";

/** Frame around every page after sign-in: a sidebar on the wide layout, bottom navigation on a phone. */
export function AppShell() {
  return (
    <div className="min-h-viewport lg:grid lg:grid-cols-[15.5rem_minmax(0,1fr)]">
      <a
        href="#main"
        className="fixed left-2 top-2 z-50 -translate-y-20 rounded-control bg-accent px-4 py-2.5 font-semibold text-on-accent focus:translate-y-0"
      >
        {t("nav.skip")}
      </a>
      <Sidebar />
      <div className="min-w-0">
        <RouteProgress />
        <Outlet />
      </div>
      <BottomNav />
      <Toaster />
      <ScrollRestoration />
    </div>
  );
}

/** The code of a page is loaded when it is first opened; on a slow connection this line shows that it is coming. */
function RouteProgress() {
  const { state } = useNavigation();
  if (state !== "loading") return null;
  return <div className="fixed inset-x-0 top-0 z-50 h-[3px] origin-left animate-progress-in bg-accent" />;
}
