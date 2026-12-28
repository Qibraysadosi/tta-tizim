/** The answers of the column wizard, from the panel's suggestions to what the API takes. No components here. */
import type { MappingAnswer, Preview } from "./api";

export interface Draft {
  /** Field -> column of the file; a field without a column is left out. */
  columns: Record<string, string>;
  /** Field -> text of the file -> code; null means "I do not know", which the next file asks again. */
  codes: Record<string, Record<string, string | null>>;
  options: Record<string, boolean | number>;
}

export type Field = Preview["fields"][number];
export type Column = Preview["headers"][number];
export type StatusField = Preview["value_fields"][number];

/**
 * Questions without a suggested answer. The server takes the wizard's answer to "is this the full list?" as confirmed and
 * then drops whoever is missing without asking again, so nobody may give it by tapping "next" three times.
 */
const NEVER_SUGGESTED = new Set(["full_snapshot"]);

/** What the user agrees to by changing nothing. */
export function suggestedDraft(preview: Preview): Draft {
  return {
    columns: Object.fromEntries(
      preview.fields.flatMap(({ name, suggested }) => (suggested === null ? [] : [[name, suggested]])),
    ),
    codes: {},
    options: Object.fromEntries(Object.entries(preview.options).filter(([name]) => !NEVER_SUGGESTED.has(name))),
  };
}

/** Questions of the wizard that still need an answer, or have one that the server would refuse. */
export const openQuestions = (preview: Preview, options: Draft["options"]): string[] =>
  Object.keys(preview.options).filter((name) => {
    const answer = options[name];
    return answer === undefined || !isWholeNumber(answer);
  });

/** Only answers that still fit the file; a draft may have been kept from before the file was mapped anew. */
export function restoreDraft(preview: Preview, kept: Partial<Draft> | null): Draft {
  const draft = suggestedDraft(preview);
  if (!kept) return draft;
  const keys = new Set(preview.headers.map(({ key }) => key));
  const names = new Set(preview.fields.map(({ name }) => name));
  const columns = Object.entries(kept.columns ?? {}).filter(([name, key]) => names.has(name) && keys.has(key));
  const options = Object.entries(kept.options ?? {}).filter(
    ([name, value]) => name in preview.options && typeof value === typeof preview.options[name],
  );
  return {
    columns: kept.columns ? Object.fromEntries(columns) : draft.columns,
    codes: kept.codes ?? {},
    options: { ...draft.options, ...Object.fromEntries(options) },
  };
}

/** What the API accepts as a number: an answer such as "4 hours" is never sent. */
export const isWholeNumber = (value: boolean | number): boolean =>
  typeof value === "boolean" || (Number.isInteger(value) && value > 0);

export type ColumnProblem = { kind: "required" } | { kind: "used_twice"; field: string };

/** What the server would refuse, found before it is asked. */
export function columnProblems(fields: readonly Field[], columns: Draft["columns"]): Record<string, ColumnProblem> {
  const problems: Record<string, ColumnProblem> = {};
  const owners = new Map<string, string>();
  for (const { name, required, shared } of fields) {
    const key = columns[name];
    if (key === undefined) {
      if (required) problems[name] = { kind: "required" };
      continue;
    }
    if (shared) continue;
    const owner = owners.get(key);
    if (owner === undefined) owners.set(key, name);
    else problems[name] = { kind: "used_twice", field: owner };
  }
  return problems;
}

/** "01.12.2026", "Se 01.12", "2026-12-01", "1-dekabr", "7": a number from 1 to 31 that is not a part of a longer one. */
const NAMES_A_DAY = /(?:^|\D)(?:0?[1-9]|[12]\d|3[01])(?:\D|$)/;

/**
 * Columns of an attendance sheet that stand for a day. The import finds them by itself; only a file with a line for
 * every day has a column with the date instead, and that one is chosen.
 */
export const dayColumns = ({ kind, headers }: Pick<Preview, "kind" | "headers">, columns: Draft["columns"]): Column[] =>
  kind === "attendance" && !(columns.day && columns.hours)
    ? headers.filter(({ key, title }) => NAMES_A_DAY.test(title) && !Object.values(columns).includes(key))
    : [];

/** Columns that nobody reads: shown so that nothing is left out without anybody noticing. */
export const unusedColumns = (preview: Pick<Preview, "kind" | "headers">, columns: Draft["columns"]): Column[] => {
  const read = new Set([...Object.values(columns), ...dayColumns(preview, columns).map(({ key }) => key)]);
  return preview.headers.filter(({ key }) => !read.has(key));
};

export const codeOf = (draft: Draft, field: string, value: StatusField["values"][number]): string | null => {
  const chosen = draft.codes[field]?.[value.raw];
  return chosen === undefined ? value.suggested : chosen;
};

export const openTexts = (draft: Draft, fields: readonly StatusField[]) =>
  fields.reduce(
    (count, { field, values }) => count + values.filter((value) => codeOf(draft, field, value) === null).length,
    0,
  );

/**
 * Where the wizard opens. A file with columns that are known from an earlier one stops only because of a new text of
 * the status: that is its only question, and nobody should look through twelve right answers to find it.
 */
export const firstStep = (preview: Preview): "columns" | "values" =>
  preview.saved_mapping &&
  preview.value_fields.some(({ values }) => values.some(({ is_new: isNew }) => isNew)) &&
  Object.keys(columnProblems(preview.fields, suggestedDraft(preview).columns)).length === 0
    ? "values"
    : "columns";

/** The texts of a status column belong to that column: another one brings other texts. */
export const previewQuery = (columns: Draft["columns"], statusFields: readonly string[]): string =>
  statusFields
    .filter((name) => columns[name] !== undefined)
    .map((name) => `pick=${encodeURIComponent(`${name}:${columns[name] ?? ""}`)}`)
    .join("&");

export function toAnswer(preview: Preview, draft: Draft): MappingAnswer {
  const values = preview.value_fields.filter(({ field }) => draft.columns[field] !== undefined);
  return {
    columns: draft.columns,
    values: Object.fromEntries(
      values.map(({ field, values: texts }) => [
        field,
        Object.fromEntries(
          texts.flatMap((text) => {
            const code = codeOf(draft, field, text);
            return code === null ? [] : [[text.raw, code]];
          }),
        ),
      ]),
    ),
    options: draft.options,
  };
}
