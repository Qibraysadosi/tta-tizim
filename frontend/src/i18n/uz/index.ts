/**
 * Uzbek (Latin) interface texts. The apostrophe in o' and g' is always the plain ' character.
 *
 * Keys are flat and grouped by prefix; every page has a file of its own. `{name}` is filled from parameters,
 * `{count}` by `tn()`. Keys built from server codes: `error.<code>`, `status.<lead status>`, `role.<role>`,
 * `source.<import kind>`.
 */
import { ads } from "./ads";
import { common } from "./common";
import { errors } from "./errors";
import { funnel } from "./funnel";
import { groups } from "./groups";
import { home } from "./home";
import { imports } from "./import";
import { leads } from "./leads";
import { operators } from "./operators";
import { reports } from "./reports";
import { settings } from "./settings";
import { tabel } from "./tabel";
import { vouchers } from "./vouchers";

/** In the order of the menu. */
export const parts = { common, errors, home, leads, operators, funnel, vouchers, groups, tabel, ads, reports, imports, settings };

export const uz = {
  ...common,
  ...errors,
  ...home,
  ...leads,
  ...operators,
  ...funnel,
  ...vouchers,
  ...groups,
  ...tabel,
  ...ads,
  ...reports,
  ...imports,
  ...settings,
} as const;
