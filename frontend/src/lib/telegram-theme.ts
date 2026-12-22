/**
 * The panel's palette in the colours of the user's Telegram theme (TZ 4.8).
 *
 * People colour Telegram as they like, and even its own themes have text that is too pale for small figures. So a theme
 * gives the direction, and every colour is moved towards black or white just as far as it takes to read it. The colours
 * of statuses and charts stay ours, because they carry meaning. They are made for our sheets: a light theme therefore
 * has white ones, a dark theme sheets that are dark enough. tokens.test.ts tries it with all kinds of themes.
 */

export interface TelegramPalette {
  scheme: "light" | "dark";
  /** Design tokens of src/styles/tokens.css with their new colours. */
  tokens: Readonly<Record<`--${string}`, string>>;
}

const [BLACK, WHITE] = ["#000000", "#ffffff"];

/** Contrast (WCAG 2) of the main text, of all other text, and of the parts of a control. */
const [MAIN_TEXT, TEXT, MARK] = [7, 4.5, 3];

/** Luminance up to which a dark surface, or from which a light one, carries the colours that stay ours. */
const LIMIT = { darkSheet: 0.026, darkGround: 0.06, lightGround: 0.66 };

const channels = (hex: string) => [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16));

/** `share` of the first colour in the second, like `color-mix(in srgb, …)`. */
function mix(first: string, second: string, share: number): string {
  const [a, b] = [channels(first), channels(second)];
  return `#${a.map((value, index) => Math.round(value * share + (b[index] ?? 0) * (1 - share)).toString(16).padStart(2, "0")).join("")}`;
}

function luminance(hex: string): number {
  const [red = 0, green = 0, blue = 0] = channels(hex).map((value) =>
    value <= 10 ? value / 255 / 12.92 : ((value / 255 + 0.055) / 1.055) ** 2.4,
  );
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
}

function contrast(first: string, second: string): number {
  const [a, b] = [luminance(first), luminance(second)];
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

/** True when a #rrggbb colour is dark, by perceived brightness (the formula of Telegram itself). */
function isDarkColour(hex: string): boolean {
  const [red = 0, green = 0, blue = 0] = channels(hex);
  return Math.sqrt(0.299 * red ** 2 + 0.587 * green ** 2 + 0.114 * blue ** 2) < 120;
}

/** The first colour on the way from `start` to `end` that is good enough, or `end`. */
function approach(start: string, end: string, isGood: (colour: string) => boolean): string {
  const steps = 25;
  for (let step = 0; step < steps; step += 1) {
    const colour = mix(end, start, step / steps);
    if (isGood(colour)) return colour;
  }
  return end;
}

const readableOn =
  (least: number, ...surfaces: string[]) =>
  (colour: string) =>
    surfaces.every((surface) => contrast(colour, surface) >= least);

/** `theme` is what Telegram sends (`tgWebAppThemeParams`). null: not a theme, or without a colour that is needed. */
export function telegramPalette(theme: unknown): TelegramPalette | null {
  const given = (name: string): string | null => {
    const colour = (theme as Record<string, unknown> | null | undefined)?.[name];
    return typeof colour === "string" && /^#[0-9a-f]{6}$/i.test(colour) ? colour : null;
  };
  const [background, text, button] = [given("bg_color"), given("text_color"), given("button_color")];
  if (!background || !text || !button) return null;

  const isDark = isDarkColour(background);
  const [paper, pencil] = isDark ? [BLACK, WHITE] : [WHITE, BLACK];

  const sheet = isDark
    ? approach(given("section_bg_color") ?? background, paper, (colour) => luminance(colour) <= LIMIT.darkSheet)
    : paper;
  const ground = approach(given("secondary_bg_color") ?? background, paper, (colour) =>
    isDark ? luminance(colour) <= LIMIT.darkGround : luminance(colour) >= LIMIT.lightGround,
  );
  const ink = approach(text, pencil, readableOn(MAIN_TEXT, sheet, ground));
  const sunken = mix(ink, sheet, 0.04);
  const tabs = mix(ink, ground, 0.06);
  const isText = readableOn(TEXT, sheet, ground, sunken, tabs);
  const ink2 = approach(mix(ink, sheet, 0.78), ink, isText);
  const line = approach(mix(ink, sheet, 0.55), ink, readableOn(MARK, sheet, sunken));
  const noStatus = mix(ink, sheet, 0.09);

  // On a dark theme the action colour is light, also as text, and carries dark words.
  const accentSoft = mix(button, sheet, isDark ? 0.26 : 0.16);
  const onAccent = isDark ? "#10181d" : WHITE;
  const accent = approach(
    mix(button, pencil, isDark ? 0.5 : 0.64),
    pencil,
    readableOn(TEXT, sheet, ground, sunken, accentSoft, onAccent),
  );

  return {
    scheme: isDark ? "dark" : "light",
    tokens: {
      "--ground": ground,
      "--sheet": sheet,
      "--raised": sheet,
      "--sunken": sunken,
      "--tabs": tabs,
      "--rule": mix(ink, sheet, 0.14),
      "--rule-strong": line,
      "--ink": ink,
      "--ink-2": ink2,
      "--ink-3": approach(mix(ink, sheet, 0.66), ink, isText),
      "--holatsiz": line,
      "--holatsiz-text": approach(ink2, ink, readableOn(TEXT, noStatus)),
      "--holatsiz-soft": noStatus,
      "--accent": accent,
      "--accent-strong": mix(accent, pencil, isDark ? 0.68 : 0.78),
      "--accent-soft": accentSoft,
      "--on-accent": onAccent,
    },
  };
}
