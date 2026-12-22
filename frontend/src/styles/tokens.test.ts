import { describe, expect, test } from "vitest";
import css from "./tokens.css?raw";

type Theme = Readonly<Record<string, string>>;

/** Variables of one block of the stylesheet, as they are written there. */
function readBlock(selector: string): Theme {
  const start = css.indexOf(`${selector} {`);
  const block = css.slice(start, css.indexOf("}", start));
  return Object.fromEntries([...block.matchAll(/--([\w-]+): ([^;]+);/g)].map(([, name = "", value = ""]) => [name, value]));
}

const channels = (hex: string) => [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16));
const linear = (hex: string) =>
  channels(hex).map((value) => (value <= 10 ? value / 255 / 12.92 : ((value / 255 + 0.055) / 1.055) ** 2.4));
const times = (rows: readonly (readonly number[])[], vector: readonly number[]) =>
  rows.map((row) => row.reduce((sum, factor, index) => sum + factor * (vector[index] ?? 0), 0));

/** WCAG 2 contrast ratio. */
function contrast(a: string, b: string): number {
  const [low = 0, high = 0] = [a, b]
    .map((hex) => times([[0.2126, 0.7152, 0.0722]], linear(hex))[0] ?? 0)
    .sort((x, y) => x - y);
  return (high + 0.05) / (low + 0.05);
}

/** Machado et al. 2009, complete loss of one kind of cones; for linear RGB. */
const VISION = {
  protanopia: [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
  deuteranopia: [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.01182, 0.04294, 0.968881]],
};
const TO_LMS = [[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]];
const TO_OKLAB = [[0.2104542553, 0.793617785, -0.0040720468], [1.9779984951, -2.428592205, 0.4505937099], [0.0259040371, 0.7827717662, -0.808675766]];

/** Distance of two colours in OKLab, times 100, as somebody with this vision sees them. */
function distance(a: string, b: string, vision: readonly (readonly number[])[]): number {
  const [first = [], second = []] = [a, b].map((hex) => {
    const seen = times(vision, linear(hex)).map((value) => Math.min(1, Math.max(0, value)));
    return times(TO_OKLAB, times(TO_LMS, seen).map(Math.cbrt));
  });
  return 100 * Math.hypot(...first.map((value, index) => value - (second[index] ?? 0)));
}

const light = readBlock(":root");
const dark = { ...light, ...readBlock(':root[data-theme="dark"]') };
const themes = { light, dark };

const STATUSES = ["keladi", "oylayapti", "kotarmadi", "rad-etdi", "raqam-yoq", "holatsiz"];
const SERIES = [1, 2, 3, 4, 5, 6, "other"].map((slot) => `series-${slot}`);
const SURFACES = ["ground", "sheet", "sunken", "raised"];

type Pair = readonly [front: string, back: string];

const TEXT_PAIRS: Pair[] = [
  ...["ink", "ink-2", "ink-3", "accent", "danger", "success", "warn"].flatMap((text) =>
    SURFACES.map((surface): Pair => [text, surface]),
  ),
  ["ink", "tabs"],
  ["ink-2", "tabs"],
  ["ink-3", "tabs"],
  ["accent", "accent-soft"],
  ["on-accent", "accent"],
  ["on-accent", "accent-strong"],
  ["on-danger", "danger"],
  ["success", "success-soft"],
  ["warn", "warn-soft"],
  ["danger", "danger-soft"],
  ...STATUSES.map((status): Pair => [`${status}-text`, `${status}-soft`]),
];

/** Bars, lines and dots stand on a sheet. The frame of a control and a lead without a status are seen everywhere. */
const MARK_PAIRS: Pair[] = [
  ...[...STATUSES, ...SERIES, "accent"].map((mark): Pair => [mark, "sheet"]),
  ...["rule-strong", "holatsiz"].flatMap((mark) => ["sheet", "sunken", "raised"].map((surface): Pair => [mark, surface])),
];

/** The pairs of a theme that are paler than they may be, with their ratio. */
const tooPale = (theme: Theme, pairs: readonly Pair[], least: number) =>
  pairs
    .map(([front, back]) => ({ pair: `${front} on ${back}`, ratio: contrast(theme[front] ?? "", theme[back] ?? "") }))
    .filter(({ ratio }) => !(ratio >= least));

describe.each(Object.entries(themes))("%s theme", (_, theme) => {
  test("text is readable, marks and frames are visible", () => {
    expect(tooPale(theme, TEXT_PAIRS, 4.5)).toEqual([]);
    expect(tooPale(theme, MARK_PAIRS, 3)).toEqual([]);
  });

  test.each(Object.entries(VISION))("statuses and series can be told apart with %s", (_name, vision) => {
    const alike = [STATUSES, SERIES].flatMap((names) =>
      names.flatMap((a, index) =>
        names
          .slice(index + 1)
          .map((b) => ({ pair: `${a} and ${b}`, distance: distance(theme[a] ?? "", theme[b] ?? "", vision) }))
          .filter((found) => !(found.distance >= 8)),
      ),
    );
    expect(alike).toEqual([]);
  });
});

/** The standard themes of Telegram: background, text, button. */
const TELEGRAM: Record<string, [string, string, string]> = {
  "iPhone, day": ["#ffffff", "#000000", "#007aff"],
  "Android, day": ["#ffffff", "#222222", "#50a8eb"],
  "computer, day": ["#ffffff", "#000000", "#40a7e3"],
  "iPhone, night": ["#2c2c2e", "#ffffff", "#3e88f7"],
  "Android, night": ["#1d2733", "#ffffff", "#50a8eb"],
  "computer, night": ["#17212b", "#f5f5f5", "#5288c1"],
};

/** Works out `var(--a, b)` and `color-mix(in srgb, a 64%, b)`. */
function resolve(value: string, theme: Theme): string {
  const variable = /^var\(--([\w-]+)(?:, (.+))?\)$/.exec(value);
  if (variable) return resolve(theme[variable[1] ?? ""] ?? variable[2] ?? "", theme);
  const mix = /^color-mix\(in srgb, (.+) (\d+)%, (.+)\)$/.exec(value);
  if (!mix) return { white: "#ffffff", black: "#000000" }[value] ?? value;
  const share = Number(mix[2]) / 100;
  const [first, second] = [mix[1], mix[3]].map((part = "") => channels(resolve(part, theme)));
  const mixed = first?.map((channel, index) => Math.round(channel * share + (second?.[index] ?? 0) * (1 - share)));
  return `#${mixed?.map((channel) => channel.toString(16).padStart(2, "0")).join("") ?? ""}`;
}

test.each(Object.entries(TELEGRAM))("inside Telegram (%s) text and marks stay visible", (name, [bg, text, button]) => {
  const isNight = name.endsWith("night");
  const written: Theme = {
    ...(isNight ? dark : light),
    ...readBlock(":root[data-telegram]"),
    ...(isNight ? readBlock(':root[data-telegram][data-theme="dark"]') : {}),
    "tg-theme-bg-color": bg,
    "tg-theme-text-color": text,
    "tg-theme-button-color": button,
  };
  const theme = Object.fromEntries(Object.entries(written).map(([key, value]) => [key, resolve(value, written)]));
  expect(tooPale(theme, TEXT_PAIRS, 4.5)).toEqual([]);
  expect(tooPale(theme, MARK_PAIRS, 3)).toEqual([]);
});
