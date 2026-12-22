import { useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { Dialog } from "@/components/ui/Dialog";
import { Icon, type IconName } from "@/components/ui/icons";
import { useCan } from "@/hooks/useAuth";
import { useFilteredLink } from "@/hooks/useFilters";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { NAVIGATION } from "./navigation";

const slotClass = (isActive: boolean) =>
  cx(
    "relative flex h-full w-full flex-col items-center justify-center gap-0.5 text-caption focus-visible:-outline-offset-2",
    // The oldest phones are 320 px wide: slightly smaller letters keep "Bosh sahifa" whole
    "max-[359px]:text-[0.6875rem] max-[359px]:tracking-tight",
    isActive
      ? "font-semibold text-accent before:absolute before:inset-x-5 before:-top-px before:h-[3px] before:rounded-b-full before:bg-accent"
      : "font-medium text-ink-2",
  );

function Slot({ icon, label }: { icon: IconName; label: string }) {
  return (
    <>
      <Icon name={icon} className="size-6" />
      <span className="max-w-full truncate px-0.5">{label}</span>
    </>
  );
}

/** Menu of a phone, under the thumb: the everyday pages and "Yana" with the rest. */
export function BottomNav() {
  const can = useCan();
  const link = useFilteredLink();
  const { pathname } = useLocation();
  const [isMoreOpen, setMoreOpen] = useState(false);

  const allowed = NAVIGATION.filter((item) => can(...item.anyOf));
  const primary = allowed.filter((item) => item.isPrimary);
  const rest = allowed.filter((item) => !item.isPrimary);

  return (
    <nav
      aria-label={t("nav.label")}
      className="fixed inset-x-0 bottom-0 z-30 border-t border-rule bg-sheet pb-safe-bottom lg:hidden"
    >
      <ul className="mx-auto flex h-bottomnav max-w-xl">
        {primary.map((item) => (
          <li key={item.path} className="min-w-0 flex-1">
            <NavLink
              to={link(item.path)}
              end={item.path === "/"}
              className={({ isActive, isPending }) => slotClass(isActive || isPending)}
            >
              <Slot icon={item.icon} label={item.title} />
            </NavLink>
          </li>
        ))}
        {rest.length > 0 && (
          <li className="min-w-0 flex-1">
            <button
              type="button"
              aria-haspopup="dialog"
              className={slotClass(rest.some((item) => pathname.startsWith(item.path)))}
              onClick={() => setMoreOpen(true)}
            >
              <Slot icon="more" label={t("nav.more")} />
            </button>
          </li>
        )}
      </ul>
      <Dialog open={isMoreOpen} onClose={() => setMoreOpen(false)} title={t("nav.more_title")}>
        <ul className="py-1.5">
          {rest.map((item) => (
            <li key={item.path}>
              <NavLink
                to={link(item.path)}
                onClick={() => setMoreOpen(false)}
                className={({ isActive }) =>
                  cx(
                    "flex min-h-[3.25rem] items-center gap-3.5 px-4 text-[1rem] focus-visible:-outline-offset-2 active:bg-sunken",
                    isActive ? "font-semibold text-accent" : "font-medium",
                  )
                }
              >
                <Icon name={item.icon} className="size-6" />
                <span className="flex-1">{item.title}</span>
                <Icon name="chevron-right" className="size-4 text-ink-3" />
              </NavLink>
            </li>
          ))}
        </ul>
      </Dialog>
    </nav>
  );
}
