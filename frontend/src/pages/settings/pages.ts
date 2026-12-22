import type { ComponentType } from "react";
import type { Permission } from "@/api/auth";
import { t } from "@/i18n";

export type SettingsGroup = "words" | "rules" | "access";

export interface SettingsPage {
  /** Under /sozlamalar. */
  path: string;
  group: SettingsGroup;
  title: string;
  text: string;
  anyOf: readonly Permission[];
  load: () => Promise<{ default: ComponentType }>;
}

const MANAGE: readonly Permission[] = ["settings:manage"];
const ACCOUNTS: readonly Permission[] = ["users:manage"];
const KEYS: readonly Permission[] = ["tokens:manage"];

const page = (
  path: string,
  group: SettingsGroup,
  name:
    | "unrecognized"
    | "courses"
    | "districts"
    | "operators"
    | "organization"
    | "cards"
    | "reactions"
    | "matching"
    | "work"
    | "exam"
    | "signers"
    | "users"
    | "tokens"
    | "audit",
  anyOf: readonly Permission[],
  load: SettingsPage["load"],
): SettingsPage => ({
  path,
  group,
  title: t(`settings.page.${name}`),
  text: t(`settings.page.${name}.text`),
  anyOf,
  load,
});

/** The sub-pages of «Sozlamalar» in the order of the list; routes.tsx makes an address for each. */
export const SETTINGS_PAGES: readonly SettingsPage[] = [
  page("tanilmaganlar", "words", "unrecognized", MANAGE, () => import("./UnrecognizedPage")),
  page("kurslar", "words", "courses", MANAGE, () => import("./CoursesPage")),
  page("tumanlar", "words", "districts", MANAGE, () => import("./DistrictsPage")),
  page("operatorlar", "words", "operators", MANAGE, () => import("./OperatorsPage")),
  page("markaz", "words", "organization", MANAGE, () => import("./OrganizationPage")),
  page("kartochka", "words", "cards", MANAGE, () => import("./CardsPage")),
  page("reaksiyalar", "rules", "reactions", MANAGE, () => import("./ReactionsPage")),
  page("solishtirish", "rules", "matching", MANAGE, () => import("./MatchingPage")),
  page("ish-vaqti", "rules", "work", MANAGE, () => import("./WorkPage")),
  page("imtihon", "rules", "exam", MANAGE, () => import("./ExamPage")),
  page("tabel", "rules", "signers", MANAGE, () => import("./SignersPage")),
  page("foydalanuvchilar", "access", "users", ACCOUNTS, () => import("./UsersPage")),
  page("tokenlar", "access", "tokens", KEYS, () => import("./TokensPage")),
  page("tarix", "access", "audit", ACCOUNTS, () => import("./AuditPage")),
];
