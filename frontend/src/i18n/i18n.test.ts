import { expect, test } from "vitest";
import { language, languages, t, tn } from ".";
import { createTranslator } from "./translator";
import { parts, uz } from "./uz";

test("fills parameters and groups the digits of numbers", () => {
  expect(t("filter.remove", { name: "Massaj" })).toBe("«Massaj» filtrini olib tashlash");
  expect(t("pagination.range", { from: 51, to: 100, total: 1284 })).toBe("51–100, jami 1\u00a0284");
  expect(t("filter.remove")).toBe("«{name}» filtrini olib tashlash");
});

test("Uzbek needs one form of a counted noun", () => {
  expect(tn("stale.days", 1, { source: "Davomat" })).toBe("Davomat: 1 kundan beri yangilanmagan.");
  expect(tn("stale.days", 12, { source: "Davomat" })).toBe("Davomat: 12 kundan beri yangilanmagan.");
});

test("a language with several forms, such as Russian, picks the right one", () => {
  const russian = createTranslator(
    { leads: { one: "{count} лид", few: "{count} лида", many: "{count} лидов", other: "{count} лида" }, title: "Лиды" },
    "ru",
  );
  expect([1, 2, 5, 21, 1284].map((count) => russian.tn("leads", count))).toEqual([
    "1 лид",
    "2 лида",
    "5 лидов",
    "21 лид",
    "1\u00a0284 лида",
  ]);
  expect(russian.t("title")).toBe("Лиды");
  expect(russian.has("title")).toBe(true);
  expect(russian.has("toString")).toBe(false);
});

test("Uzbek is the language of the panel", () => {
  expect(language).toBe(languages.uz);
});

test("Uzbek texts use the plain apostrophe and no letters of another alphabet", () => {
  const wrong = Object.entries(uz).filter(([, text]) => /[ʻʼ‘’`]|[а-яёўқғҳ]/i.test(text));
  expect(wrong).toEqual([]);
});

test("every key is defined in one file only", () => {
  const keys = Object.values(parts).flatMap((part) => Object.keys(part));
  expect(keys.filter((key, index) => keys.indexOf(key) !== index)).toEqual([]);
  expect(keys).toHaveLength(Object.keys(uz).length);
});
