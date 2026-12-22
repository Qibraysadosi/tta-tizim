import { NavLink } from "react-router-dom";
import { Icon } from "@/components/ui/icons";
import { useCan } from "@/hooks/useAuth";
import { useFilteredLink } from "@/hooks/useFilters";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { BrandMark } from "./BrandMark";
import { NAVIGATION } from "./navigation";
import { ProfileMenu } from "./ProfileMenu";

/** Menu of the wide layout. The open page is an index tab: it has the colour of the page and joins it. */
export function Sidebar() {
  const can = useCan();
  const link = useFilteredLink();
  return (
    <div className="sticky top-0 z-30 hidden h-dvh flex-col border-r border-rule bg-tabs lg:flex">
      <div className="flex items-center gap-2.5 px-5 pb-6 pt-7">
        <BrandMark className="size-7 text-accent" />
        <p className="font-semibold leading-5">{t("app.title")}</p>
      </div>
      <nav aria-label={t("nav.label")} className="-mr-px flex-1 overflow-y-auto overflow-x-hidden pl-3">
        <ul className="space-y-0.5">
          {NAVIGATION.filter((item) => can(...item.anyOf)).map((item) => (
            <li key={item.path}>
              <NavLink
                to={link(item.path)}
                end={item.path === "/"}
                className={({ isActive, isPending }) =>
                  cx(
                    "relative flex min-h-10 items-center gap-3 rounded-l-control border border-r-0 pl-3 pr-2 focus-visible:-outline-offset-2",
                    isActive || isPending
                      ? "border-rule bg-ground font-semibold text-ink before:absolute before:inset-y-2 before:left-0 before:w-[3px] before:rounded-r-full before:bg-accent"
                      : "border-transparent font-medium text-ink-2 hover:text-ink",
                  )
                }
              >
                <Icon name={item.icon} />
                {item.title}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <div className="border-t border-rule p-3">
        <ProfileMenu variant="sidebar" />
      </div>
    </div>
  );
}
