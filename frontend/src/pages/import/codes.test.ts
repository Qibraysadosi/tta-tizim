/**
 * Every code that the server can send about an import needs a text. The codes are read from the backend and from the
 * documentation, so a new one without a text fails here and not on the owner's phone.
 */
import { describe, expect, test } from "vitest";
import type { ImportKind } from "@/api/meta";
import { hasMessage } from "@/i18n";
import { FACT_KEYS } from "./facts";
import { groupProblems } from "./problems";

const sources = import.meta.glob<string>(
  ["../../../../backend/app/services/importers/*.py", "../../../../backend/app/api/routes/imports.py"],
  { query: "?raw", import: "default", eager: true },
);
const docs = import.meta.glob<string>("../../../../docs/IMPORT*.md", { query: "?raw", import: "default", eager: true });

const code = Object.values(sources).join("\n");
const doc = (name: string) => Object.entries(docs).find(([path]) => path.endsWith(name))?.[1] ?? "";

const all = (text: string, pattern: RegExp) => [...new Set([...text.matchAll(pattern)].map((match) => match[1] ?? ""))];

/** The part of a document under a heading, up to the next heading of the same or a higher level. */
function section(text: string, heading: string): string {
  const start = text.indexOf(`\n${heading}\n`);
  if (start < 0) throw new Error(`no section ${heading}`);
  const level = heading.split(" ")[0] ?? "#";
  const rest = text.slice(start + heading.length + 2);
  const end = rest.search(new RegExp(`^#{1,${level.length}} `, "m"));
  return end < 0 ? rest : rest.slice(0, end);
}

/** Codes in backticks of the first column of the tables: "| `no_group` | …", "| `days_new`, `days_updated` | …". */
const tableCodes = (text: string) =>
  text
    .split("\n")
    .filter((line) => line.startsWith("| `"))
    .flatMap((line) => all((line.split(" | ")[0] ?? "").replaceAll("|", ""), /`([a-z_]+)`/g));

const missing = (codes: readonly string[], prefix: string) => codes.filter((name) => !hasMessage(`${prefix}${name}`));

test("the sources and the documentation are found", () => {
  expect(Object.keys(sources).length).toBeGreaterThan(8);
  expect(Object.keys(docs)).toHaveLength(2);
});

test("why a file was not imported, and refused answers of the wizard", () => {
  const raised = all(code, /(?:ImportFailed|ApiError)\(\s*(?:\d+,\s*)?"([a-z_]+)"/g);
  expect(raised).toEqual(expect.arrayContaining(["file_has_password", "telegram_html", "mapping_field_required"]));
  // Codes that the life cycle passes on: ImportFailed("a" if … else "b").
  const either = all(code, /ImportFailed\(\s*"[a-z_]+" if [^)]*else "([a-z_]+)"/g);
  const documented = tableCodes(
    section(doc("IMPORT.md"), "## Xato kodlari").split("**Qatordagi muammolar**")[0]?.replace(/^\| `looks.*$/m, "") ?? "",
  );
  expect(documented).toEqual(expect.arrayContaining(["file_not_xlsx", "expired", "import_not_waiting"]));
  const telegram = tableCodes(section(doc("IMPORT-TELEGRAM.md"), "## Xato kodlari"));
  expect(missing([...raised, ...either, ...documented, ...telegram], "error.")).toEqual([]);
});

test("the question that a running import raises", () => {
  const questions = all(code, /ImportQuestion\(\s*"([a-z_]+)"/g);
  expect(questions).toEqual(["looks_partial"]);
  expect(missing(questions, "import.question.")).toEqual([]);
});

describe("rows with a problem", () => {
  const inCode = [
    // fail(row, "code", …), note(row, "code", …), _refuse(table, record, "code", …)
    ...all(code, /\.(?:fail|note)\([^,"\n]+, "([a-z_]+)"/g),
    ...all(code, /_refuse\([^"\n]*"([a-z_]+)"/g),
    ...all(code, /(?:_WrongRow|_note)\((?:record, )?"([a-z_]+)"/g),
    // One of two codes: code = "student_repeated" if student else "student_ambiguous"
    ...all(code, /(?:code = |_refuse\([^"\n]*)"([a-z_]+)" if /g),
    ...all(code, /(?:code = |_refuse\([^"\n]*)"[a-z_]+" if [a-z_ ]+ else "([a-z_]+)"/g),
  ];
  const inDocs = [
    ...tableCodes(section(doc("IMPORT.md"), "### Davomatdagi xatolar")),
    ...tableCodes(section(doc("IMPORT.md"), "## Xato kodlari").split("**Qatordagi muammolar**")[1] ?? ""),
  ];

  test("each has a text", () => {
    expect(inCode).toEqual(expect.arrayContaining(["no_name_and_phone", "hours_invalid", "telegram_bad_message"]));
    expect(inDocs).toEqual(expect.arrayContaining(["student_ambiguous", "phone_invalid", "same_days_twice"]));
    expect(inCode).toEqual(expect.arrayContaining(["spend_invalid", "number_invalid"]));
    expect(missing([...inCode, ...inDocs], "import.row.")).toEqual([]);
  });

  test("the page and the documentation agree on whether the row was taken", () => {
    const table = section(doc("IMPORT.md"), "## Xato kodlari").split("**Qatordagi muammolar**")[1] ?? "";
    const documented = table
      .split("\n")
      .flatMap((line) => {
        const [, name, answer] = /^\| `([a-z_]+)` .*\| (ha|yo'q)[^|]*\|$/.exec(line) ?? [];
        return name === undefined ? [] : [[name, answer === "yo'q"] as const];
      });
    expect(documented.length).toBeGreaterThan(10);
    const shown = documented.map(([name]) => {
      const [group] = groupProblems([{ row: 1, code: name, column: null, params: {} }], "sheet");
      return [name, group?.isRefused];
    });
    expect(shown).toEqual(documented);
  });
});

test("every column that the wizard asks for has a name", () => {
  for (const kind of ["sheet", "voucher", "attendance", "ads"] satisfies ImportKind[]) {
    const source = Object.entries(sources).find(([path]) => path.endsWith(`/${kind}.py`))?.[1] ?? "";
    const fields = all(source, /FieldSpec\(\s*"([a-z_]+)"/g);
    expect(fields.length, kind).toBeGreaterThan(3);
    expect(missing(fields, `import.field.${kind}.`)).toEqual([]);
  }
});

test("every counter of the result has a sentence", () => {
  const importMd = doc("IMPORT.md");
  const telegramMd = doc("IMPORT-TELEGRAM.md");
  const documented: Record<ImportKind, string[]> = {
    sheet: tableCodes(section(importMd, "### Natijadagi qo'shimcha sonlar").split("\n## ")[0] ?? ""),
    voucher: tableCodes(section(section(importMd, "## Vaucher ro'yxati"), "### Natijadagi qo'shimcha sonlar")),
    attendance: tableCodes(section(importMd, "### Davomat natijasidagi sonlar")),
    ads: tableCodes(section(importMd, "### Reklama natijasidagi qo'shimcha sonlar")),
    telegram: tableCodes(section(telegramMd, "### Natijadagi sonlar").split("| `skipped` |")[0] ?? ""),
  };
  for (const [kind, keys] of Object.entries(documented)) {
    expect(keys.length, kind).toBeGreaterThan(3);
    expect(FACT_KEYS[kind as ImportKind], kind).toEqual(expect.arrayContaining(keys));
  }
  const skipped = tableCodes(section(telegramMd, "### Natijadagi sonlar").split("| `skipped` | Sababi |")[1] ?? "");
  expect(skipped).toEqual(expect.arrayContaining(["not_card", "no_lead", "unsupported"]));
  expect(missing(skipped, "import.skipped.")).toEqual([]);
});
