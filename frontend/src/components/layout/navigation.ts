import type { ComponentType } from "react";
import type { Permission } from "@/api/auth";
import type { IconName } from "@/components/ui/icons";
import { t } from "@/i18n";

export interface NavItem {
  path: string;
  title: string;
  icon: IconName;
  /** The page is open to users with at least one of these permissions; others do not see it in the menu. */
  anyOf: readonly Permission[];
  /** Has its own slot in the bottom navigation of a phone; the others are behind "Yana". */
  isPrimary?: boolean;
  /** Code of the page, loaded when it is first opened. */
  load: () => Promise<{ default: ComponentType }>;
}

/** Every page of the menu in its fixed order (TZ 4.8) with the access rules of TZ 4.11. Routes are made from it. */
export const NAVIGATION: readonly NavItem[] = [
  {
    path: "/",
    title: t("nav.home"),
    icon: "home",
    anyOf: ["overview:view"],
    isPrimary: true,
    load: () => import("@/pages/HomePage"),
  },
  {
    path: "/lidlar",
    title: t("nav.leads"),
    icon: "leads",
    anyOf: ["own:view", "all:view"],
    isPrimary: true,
    load: () => import("@/pages/LeadsPage"),
  },
  {
    path: "/operatorlar",
    title: t("nav.operators"),
    icon: "operators",
    anyOf: ["own:view", "all:view"],
    isPrimary: true,
    load: () => import("@/pages/OperatorsPage"),
  },
  {
    path: "/voronka",
    title: t("nav.funnel"),
    icon: "funnel",
    anyOf: ["all:view"],
    isPrimary: true,
    load: () => import("@/pages/FunnelPage"),
  },
  {
    path: "/vaucher",
    title: t("nav.vouchers"),
    icon: "vouchers",
    anyOf: ["all:view"],
    load: () => import("@/pages/VouchersPage"),
  },
  {
    path: "/guruhlar",
    title: t("nav.groups"),
    icon: "groups",
    anyOf: ["all:view"],
    load: () => import("@/pages/GroupsPage"),
  },
  {
    path: "/tabel",
    title: t("nav.tabel"),
    icon: "tabel",
    anyOf: ["all:view"],
    load: () => import("@/pages/TabelPage"),
  },
  {
    path: "/reklama",
    title: t("nav.ads"),
    icon: "ads",
    anyOf: ["all:view"],
    load: () => import("@/pages/AdsPage"),
  },
  {
    path: "/hisobotlar",
    title: t("nav.reports"),
    icon: "reports",
    anyOf: ["export"],
    load: () => import("@/pages/ReportsPage"),
  },
  {
    path: "/import",
    title: t("nav.import"),
    icon: "import",
    anyOf: ["import"],
    load: () => import("@/pages/ImportPage"),
  },
  {
    path: "/sozlamalar",
    title: t("nav.settings"),
    icon: "settings",
    anyOf: ["settings:manage", "users:manage", "tokens:manage"],
    load: () => import("@/pages/SettingsPage"),
  },
];
