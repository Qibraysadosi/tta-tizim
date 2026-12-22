import { expect, test } from "vitest";
import css from "./tokens.css?raw";

/** Variables of one theme; the dark block only overrides, so it is read on top of the light one. */
function readTheme(selector: string): Record<string, string> {
  const start = css.indexOf(`${selector} {`);
  const block = css.slice(start, css.indexOf("\n}", start));
  const colours = [...block.matchAll(/--([\w-]+): (#[0-9a-f]{6});/g)];
  return Object.fromEntries(colours.map(([, name = "", hex = ""]) => [name, hex]));
}

const light = readTheme(":root");
const themes = { light, dark: { ...light, ...readTheme(':root[data-theme="dark"]') } };

/** WCAG 2 relative luminance and contrast ratio. */
function luminance(hex: string): number {
  const [r = 0, g = 0, b = 0] = [1, 3, 5].map((start) => {
    const channel = parseInt(hex.slice(start, start + 2), 16) / 255;
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [low = 0, high = 0] = [luminance(a), luminance(b)].sort((x, y) => x - y);
  return (high + 0.05) / (low + 0.05);
}

const STATUSES = ["keladi", "oylayapti", "kotarmadi", "rad-etdi", "raqam-yoq"];
const SURFACES = ["ground", "sheet", "sunken", "raised"];

const TEXT_PAIRS: [text: string, background: string][] = [
  ...["ink", "ink-2", "ink-3", "accent", "danger", "success", "warn"].flatMap((text) =>
    SURFACES.map((surface): [string, string] => [text, surface]),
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
  ...[...STATUSES, "holatsiz"].map((status): [string, string] => [`${status}-text`, `${status}-soft`]),
];

const MARKS = [...STATUSES, ...[1, 2, 3, 4, 5, 6].map((slot) => `series-${slot}`), "accent", "rule-strong"];

test.each(Object.entries(themes))("%s theme: text is readable, marks and frames are visible", (_, theme) => {
  const ratio = (a: string, b: string) => contrast(theme[a] ?? "", theme[b] ?? "");

  const pale = TEXT_PAIRS.filter(([text, background]) => !(ratio(text, background) >= 4.5));
  expect(pale).toEqual([]);
  expect(MARKS.filter((mark) => !(ratio(mark, "sheet") >= 3))).toEqual([]);
});
