/**
 * Codes of refused settings, of refused edits and of the audit trail are read from the backend: a new one without a text
 * fails here. The same idea as src/pages/import/codes.test.ts.
 */
import { describe, expect, test } from "vitest";
import { hasMessage } from "@/i18n";
import { isKnownAction } from "./audit";
import { STANDARD_WORDS } from "./card-words";

const files = import.meta.glob<string>("../../../../backend/app/**/*.py", { query: "?raw", import: "default", eager: true });
const read = (path: string): string => {
  const found = Object.entries(files).find(([name]) => name.endsWith(`/backend/app/${path}`))?.[1];
  if (!found) throw new Error(`${path} is not in the backend any more`);
  return found;
};

const all = (text: string, pattern: RegExp) => [...new Set([...text.matchAll(pattern)].map((match) => match[1] ?? ""))];
const missing = (codes: readonly string[], prefix: string) => codes.filter((code) => !hasMessage(`${prefix}${code}`));

test("rules of the settings that pydantic does not know", () => {
  const rules = all(read("services/app_settings.py"), /PydanticCustomError\(\s*"([a-z_]+)"/g);
  expect(rules).toEqual(expect.arrayContaining(["priority_incomplete", "not_an_emoji", "invisible_character"]));
  const ofCards = all(read("services/leads_card.py"), /PydanticCustomError\(\s*"([a-z_]+)"/g);
  expect(ofCards).toContain("no_words");
  expect(missing([...rules, ...ofCards], "settings.problem.")).toEqual([]);
});

test("the standard words of the cards are those of the backend", () => {
  const source = read("services/leads_card.py");
  const lists = source.slice(source.indexOf("class CardFormats")).matchAll(/^ {4}([a-z_]+): tuple\[str, \.\.\.\] = _list\(([^)]*)\)/gm);
  const words = [...lists].map(([, field = "", body = ""]) => [
    field,
    [...body.matchAll(/"([^"]*)"/g)]
      .map(([, text = ""]) => text)
      .join("")
      .split(",")
      .map((word) => word.trim()),
  ]);
  expect(Object.fromEntries(words)).toEqual(STANDARD_WORDS);
});

test("limits of the settings: the pydantic errors that they can cause", () => {
  const limits = all(read("services/app_settings.py"), /Field\([^)]*?\b(ge|gt|le|lt|max_length)=/g);
  const codes: Record<string, string> = {
    ge: "greater_than_equal",
    gt: "greater_than",
    le: "less_than_equal",
    lt: "less_than",
    max_length: "string_too_long",
  };
  expect(limits.length).toBeGreaterThan(2);
  expect(missing(limits.map((name) => codes[name] ?? name), "settings.problem.")).toEqual([]);
  const types = ["int_from_float", "float_parsing", "date_from_datetime_parsing", "time_parsing", "enum"];
  expect(missing(types, "settings.problem.")).toEqual([]);
});

test("refusals of the settings, the dictionaries and the accounts", () => {
  const codes = [
    ...all(read("services/dictionary_admin.py"), /ApiError\(\s*\d+,\s*"([a-z_]+)"/g),
    ...all(read("services/users.py"), /ApiError\(\s*\d+,\s*"([a-z_]+)"/g),
    ...all(read("services/api_tokens.py"), /ApiError\(\s*\d+,\s*"([a-z_]+)"/g),
    ...all(read("services/phone_search.py"), /refuse_too_many\([^"]*"([a-z_]+)"/g),
    ...all(read("api/routes/settings.py"), /ApiError\(\s*\d+,\s*"([a-z_]+)"/g),
    ...all(read("api/errors.py"), /ApiError\(\s*\d+,\s*"([a-z_]+)"/g),
    ...all(read("main.py"), /ApiError\(\s*\d+,\s*"([a-z_]+)"/g),
    // f"{column.key}_taken" of two columns of an operator
    "telegram_id_taken",
    "telegram_username_taken",
  ];
  expect(codes).toEqual(expect.arrayContaining(["spelling_taken", "last_admin", "too_many_searches", "settings_invalid", "body_too_large"]));
  // Refusals of the sign-in itself and of a script's token never reach these pages.
  const elsewhere = ["login_failed", "telegram_not_configured", "telegram_not_linked", "too_many_attempts", "token_invalid"];
  expect(missing(codes.filter((code) => !elsewhere.includes(code)), "error.")).toEqual([]);
});

test("why a recalculation has stopped", () => {
  const states = all(read("services/recalculate.py"), /return "([a-z_]+)" if is_abandoned|state\.failure = [^"\n]*"([a-z_]+)"/g);
  expect(states).toContain("interrupted");
  expect(missing(["interrupted", "internal"], "settings.recalculation_failed.")).toEqual([]);
});

describe("audit trail", () => {
  const actions = [
    ...all(read("services/importers/service.py"), /_record\(db, "([a-z_]+)"/g),
    ...all(read("services/exports/storage.py"), /_record\(db, "([a-z_]+)"/g),
    ...all(read("services/api_tokens.py"), /_record\(db, "([a-z_]+)"/g),
    ...all(read("services/users.py"), /audit\.record\(\s*db,\s*"([a-z_]+)"/g),
    ...all(read("api/routes/auth.py"), /audit\.record\(\s*db,\s*"([a-z_]+)"/g),
    ...all(read("api/routes/settings.py"), /audit\.record\(\s*edit\.db,\s*"([a-z_]+)"/g),
    ...all(read("services/audit.py"), /^LOGIN\w* = "([a-z_]+)"/gm),
    ...all(read("services/phone_search.py"), /^ACTION = "([a-z_]+)"/gm),
    // f"{label}_{what}" of the dictionaries
    ...["course", "district", "operator"].flatMap((label) => [`${label}_created`, `${label}_updated`]),
    "organization_updated",
  ];

  test("every action has a sentence", () => {
    expect(actions).toEqual(
      expect.arrayContaining(["import_done", "report_created", "token_revoked", "user_updated", "login", "settings_updated"]),
    );
    expect(actions.filter((action) => !isKnownAction(action))).toEqual([]);
  });

  test("every section and field of the settings has a name", () => {
    const source = read("services/app_settings.py");
    const sections = all(source.slice(source.indexOf("SECTIONS: dict")), /^ {4}"([a-z_]+)": /gm);
    expect(sections).toContain("status_map");
    expect(missing(sections, "settings.audit.section.")).toEqual([]);
    const fields = all(source.slice(0, source.indexOf("class FreshnessSettings")), /^ {4}([a-z_0-9]+): [a-zA-Z]/gm);
    expect(fields).toEqual(expect.arrayContaining(["q3_enabled", "neglect_hours", "director_name"]));
    expect(missing(fields, "settings.audit.field.")).toEqual([]);
  });
});
