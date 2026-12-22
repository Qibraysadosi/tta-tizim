import { groupDigits } from "@/lib/digits";

/** Values for the `{name}` places of a message. Numbers are grouped: 12345 -> "12 345". */
export type Params = Readonly<Record<string, string | number>>;

/** Forms of a counted noun. Uzbek has one form ("5 ta lid"); Russian needs `one`, `few` and `many`. */
export type PluralForms = Partial<Record<Intl.LDMLPluralRule, string>> & { other: string };

export type Message = string | PluralForms;

export type Dictionary<Key extends string> = Readonly<Record<Key, Message>>;

function fill(text: string, params: Params): string {
  return text.replace(/\{(\w+)\}/g, (placeholder, name: string) => {
    const value = params[name];
    if (value === undefined) return placeholder;
    return typeof value === "number" ? groupDigits(value, 2) : value;
  });
}

export function createTranslator<Key extends string>(dictionary: Dictionary<Key>, locale: string) {
  const plural = new Intl.PluralRules(locale);

  /** Text by key: `t("filter.remove", { name: "Massaj" })`. */
  const t = (key: Key, params: Params = {}): string => {
    const message = dictionary[key];
    return fill(typeof message === "string" ? message : message.other, params);
  };

  /** Text with a counted noun: `tn("stale.days", 5, { source })`. `{count}` is filled automatically. */
  const tn = (key: Key, count: number, params: Params = {}): string => {
    const message = dictionary[key];
    const text = typeof message === "string" ? message : (message[plural.select(count)] ?? message.other);
    return fill(text, { ...params, count });
  };

  /** True when the dictionary has this key: for keys built from server codes, such as `error.<code>`. */
  const has = (key: string): key is Key => Object.hasOwn(dictionary, key);

  return { t, tn, has };
}
