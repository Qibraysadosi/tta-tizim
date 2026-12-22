import type { Config } from "tailwindcss";

const token = (name: string) => `var(--${name})`;

/** A lead status has three uses: mark (bars, dots), text and soft background (badges). */
const status = (name: string) => ({
  DEFAULT: token(name),
  text: token(`${name}-text`),
  soft: token(`${name}-soft`),
});

/** Tailwind's own palette and type scale are replaced, so a class can only refer to a design token. */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: ["selector", '[data-theme="dark"]'],
  theme: {
    screens: { sm: "640px", lg: "1024px", xl: "1280px" },
    colors: {
      transparent: "transparent",
      current: "currentColor",
      ground: token("ground"),
      sheet: token("sheet"),
      sunken: token("sunken"),
      raised: token("raised"),
      tabs: token("tabs"),
      // Not a variable: older browsers do not pass variables on to the backdrop of a dialog.
      scrim: "rgb(7 18 20 / 0.5)",
      rule: { DEFAULT: token("rule"), strong: token("rule-strong") },
      ink: { DEFAULT: token("ink"), 2: token("ink-2"), 3: token("ink-3") },
      accent: { DEFAULT: token("accent"), strong: token("accent-strong"), soft: token("accent-soft") },
      "on-accent": token("on-accent"),
      success: { DEFAULT: token("success"), soft: token("success-soft") },
      warn: { DEFAULT: token("warn"), soft: token("warn-soft") },
      danger: { DEFAULT: token("danger"), soft: token("danger-soft") },
      "on-danger": token("on-danger"),
      keladi: status("keladi"),
      oylayapti: status("oylayapti"),
      kotarmadi: status("kotarmadi"),
      "rad-etdi": status("rad-etdi"),
      "raqam-yoq": status("raqam-yoq"),
      holatsiz: status("holatsiz"),
      series: {
        1: token("series-1"),
        2: token("series-2"),
        3: token("series-3"),
        4: token("series-4"),
        5: token("series-5"),
        6: token("series-6"),
        other: token("series-other"),
      },
    },
    fontFamily: {
      sans: ['"Golos Text Variable"', '"Golos fallback"', "system-ui", "sans-serif"],
    },
    fontSize: {
      caption: ["0.75rem", "1rem"],
      small: ["0.8125rem", "1.125rem"],
      body: ["0.9375rem", "1.375rem"],
      lead: ["1.0625rem", "1.5rem"],
      title: ["1.25rem", "1.625rem"],
      heading: ["1.75rem", "2.125rem"],
      "figure-sm": ["1.375rem", "1.625rem"],
      // Slightly smaller on the narrowest phones, where a tile is only 148 px wide inside
      figure: ["clamp(1.625rem, 8vw, 2rem)", "2.25rem"],
      "figure-lg": ["3.75rem", "3.75rem"],
    },
    borderRadius: {
      none: "0",
      mark: "3px",
      badge: "5px",
      control: "8px",
      sheet: "12px",
      drawer: "18px",
      full: "9999px",
    },
    boxShadow: { float: token("shadow-float"), none: "none" },
    extend: {
      spacing: {
        "safe-top": "var(--safe-top)",
        "safe-bottom": "var(--safe-bottom)",
        topbar: "var(--topbar-height)",
        bottomnav: "var(--bottomnav-height)",
      },
      keyframes: {
        "drawer-in": { from: { transform: "translateY(24px)", opacity: "0" } },
        "fade-in": { from: { opacity: "0" } },
        pulse: { "50%": { opacity: "0.55" } },
        "progress-in": { from: { transform: "scaleX(0)" }, to: { transform: "scaleX(0.9)" } },
      },
      animation: {
        "drawer-in": "drawer-in 180ms cubic-bezier(0.2, 0.8, 0.2, 1)",
        "fade-in": "fade-in 140ms ease-out",
        // For words that are only needed when something takes long
        late: "fade-in 300ms ease-out 3s backwards",
        "progress-in": "progress-in 6s cubic-bezier(0.1, 0.7, 0.2, 1) 120ms both",
      },
    },
  },
  plugins: [],
} satisfies Config;
