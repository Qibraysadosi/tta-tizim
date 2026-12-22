import { readPreference } from "@/lib/storage";
import { createTranslator, type Dictionary } from "./translator";
import { uz } from "./uz";

export type MessageKey = keyof typeof uz;

interface Language {
  /** Name in the language itself, for a language switch. */
  name: string;
  /** BCP 47 tag: `<html lang>` and plural rules. */
  locale: string;
  dictionary: Dictionary<MessageKey>;
}

/**
 * Interface languages. To add Russian: create `ru.ts` with the same keys (`satisfies Dictionary<MessageKey>`;
 * counted nouns take `{ one, few, many, other }`) and add one line here. A language switch then only stores the
 * code under `LANGUAGE_KEY` and reloads the page.
 */
export const languages = {
  uz: { name: "O'zbekcha", locale: "uz-Latn-UZ", dictionary: uz },
} satisfies Record<string, Language>;

export type LanguageCode = keyof typeof languages;

export const LANGUAGE_KEY = "tta-language";

function savedLanguage(): LanguageCode {
  const code = readPreference(LANGUAGE_KEY);
  return code !== null && Object.hasOwn(languages, code) ? (code as LanguageCode) : "uz";
}

export const language: Language = languages[savedLanguage()];

export const { t, tn, has: hasMessage } = createTranslator(language.dictionary, language.locale);
