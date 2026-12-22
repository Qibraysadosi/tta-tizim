import { describe, expect, test } from "vitest";
import { telegramPalette } from "@/lib/telegram-theme";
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

/** Themes as Telegram sends them; what is left out here it may leave out, too. */
const DAY = { bg_color: "#ffffff", secondary_bg_color: "#efeff4", section_bg_color: "#ffffff", text_color: "#000000", button_color: "#007aff" };
const NIGHT = { bg_color: "#000000", secondary_bg_color: "#1c1c1d", section_bg_color: "#2c2c2e", text_color: "#ffffff", button_color: "#3e88f7" };
const TELEGRAM: Record<string, Record<string, string>> = {
  "iPhone, day": DAY,
  "iPhone, night": NIGHT,
  "iPhone, tinted": { bg_color: "#18222d", section_bg_color: "#21303f", text_color: "#ffffff", button_color: "#2ea6ff" },
  "Android, day": { bg_color: "#ffffff", secondary_bg_color: "#f0f0f0", text_color: "#222222", button_color: "#50a8eb" },
  "Android, night": { bg_color: "#1d2733", secondary_bg_color: "#151e27", text_color: "#ffffff", button_color: "#50a8eb" },
  "computer, day": { bg_color: "#ffffff", secondary_bg_color: "#f1f1f1", text_color: "#000000", button_color: "#40a7e3" },
  "computer, night": { bg_color: "#17212b", secondary_bg_color: "#232e3c", text_color: "#f5f5f5", button_color: "#5288c1" },
  "yellow buttons": { ...DAY, button_color: "#ffd54a" },
  "white buttons": { ...DAY, button_color: "#ffffff" },
  "black buttons at night": { ...NIGHT, button_color: "#000000" },
  sepia: { bg_color: "#f4ecd8", secondary_bg_color: "#e9dfc4", section_bg_color: "#fbf5e6", text_color: "#8a6d4b", button_color: "#a0692a" },
  "neither day nor night": { bg_color: "#3f6d8e", secondary_bg_color: "#6f8fa6", section_bg_color: "#4a7ca0", text_color: "#c3d5e0", button_color: "#9ad0ff" },
  "white sections at night": { ...NIGHT, section_bg_color: "#ffffff" },
  "one colour for everything": { bg_color: "#808080", text_color: "#808080", button_color: "#808080" },
};

function insideTelegram(theme: Record<string, string>): Theme {
  const palette = telegramPalette(theme);
  if (!palette) throw new Error("Telegram's theme is not used");
  const tokens = Object.entries(palette.tokens).map(([name, colour]) => [name.slice(2), colour]);
  return { ...themes[palette.scheme], ...(Object.fromEntries(tokens) as Theme) };
}

test.each(Object.entries(TELEGRAM))("inside Telegram (%s) text and marks stay visible", (_, given) => {
  const theme = insideTelegram(given);
  expect(tooPale(theme, TEXT_PAIRS, 4.5)).toEqual([]);
  expect(tooPale(theme, MARK_PAIRS, 3)).toEqual([]);
});

test("nobody can choose a Telegram theme that makes the panel hard to read", () => {
  let seed = 20_261_222;
  const colour = () => {
    seed = (seed * 48_271) % 2_147_483_647; // the same colours in every run
    return `#${(seed % 0x1000000).toString(16).padStart(6, "0")}`;
  };
  for (let count = 0; count < 2_000; count += 1) {
    const given = { bg_color: colour(), secondary_bg_color: colour(), section_bg_color: colour(), text_color: colour(), button_color: colour() };
    const theme = insideTelegram(given);
    expect([...tooPale(theme, TEXT_PAIRS, 4.5), ...tooPale(theme, MARK_PAIRS, 3)], JSON.stringify(given)).toEqual([]);
  }
});

test("a theme that is readable as it is keeps its colours", () => {
  expect(insideTelegram(DAY)).toMatchObject({ ground: "#efeff4", sheet: "#ffffff", ink: "#000000", accent: "#004ea3" });
  expect(insideTelegram(NIGHT)).toMatchObject({ ground: "#1c1c1d", sheet: "#2c2c2e", ink: "#ffffff", accent: "#9fc4fb" });
});
