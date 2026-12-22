/** Our own icons: one 24x24 grid, one stroke width, no fills. The name says what is drawn or where it is used. */

/** A circle as path data, so that every icon stays a single `<path>`. */
const circle = (x: number, y: number, r: number) =>
  `M${x - r} ${y}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;

const shapes = {
  // Pages
  home: "M4 10.75 12 4.25l8 6.5V19.5h-5.5V14h-5v5.5H4z",
  leads: `M5 5.25h14A1.75 1.75 0 0 1 20.75 7v10A1.75 1.75 0 0 1 19 18.75H5A1.75 1.75 0 0 1 3.25 17V7A1.75 1.75 0 0 1 5 5.25z${circle(8.75, 10.25, 1.75)}M5.9 15.5c.5-1.6 1.5-2.25 2.85-2.25s2.35.65 2.85 2.25M14.25 10h3.25M14.25 13.75h3.25`,
  operators:
    "M4.25 14v-2a7.75 7.75 0 0 1 15.5 0v2M5.75 13h1A1.25 1.25 0 0 1 8 14.25v3a1.25 1.25 0 0 1-1.25 1.25h-1a1.5 1.5 0 0 1-1.5-1.5v-2.5a1.5 1.5 0 0 1 1.5-1.5zM18.25 13h-1A1.25 1.25 0 0 0 16 14.25v3a1.25 1.25 0 0 0 1.25 1.25h1a1.5 1.5 0 0 0 1.5-1.5v-2.5a1.5 1.5 0 0 0-1.5-1.5zM18.5 18.5c0 1.5-1.4 2.25-3.5 2.25h-2",
  funnel: "M3.75 5h16.5l-6.5 7.75V19l-3.5-2v-4.25z",
  vouchers:
    "M5.25 6h13.5a1.5 1.5 0 0 1 1.5 1.5v2.25a2.25 2.25 0 0 0 0 4.5v2.25a1.5 1.5 0 0 1-1.5 1.5H5.25a1.5 1.5 0 0 1-1.5-1.5v-2.25a2.25 2.25 0 0 0 0-4.5V7.5a1.5 1.5 0 0 1 1.5-1.5zM8.75 12.25l2.25 2.25 4.5-4.75",
  groups: `${circle(9, 8.5, 3.25)}M3 19c.45-3.4 2.7-5 6-5s5.55 1.6 6 5M15.5 5.5a3.25 3.25 0 0 1 0 6M17.5 14.4c2 .65 3.15 2.2 3.5 4.6`,
  tabel:
    "M5 4.75h14a1.5 1.5 0 0 1 1.5 1.5v11.5a1.5 1.5 0 0 1-1.5 1.5H5a1.5 1.5 0 0 1-1.5-1.5V6.25A1.5 1.5 0 0 1 5 4.75zM3.5 9.5h17M3.5 14.4h17M9.25 9.5v9.75M14.9 9.5v9.75",
  ads: "M4 9.75v4.5h3.25l8.25 4.5V5.25l-8.25 4.5zM18.5 9.25a4 4 0 0 1 0 5.5M7.5 14.5l1.25 5h2.5l-.9-3.4",
  reports: "M6 3.75h8l4.25 4.25v12.25H6zM14 3.75V8h4.25M12.1 11.25v5.5M9.75 14.5l2.35 2.35 2.35-2.35",
  import: "M4.25 15v3.25a1.5 1.5 0 0 0 1.5 1.5h12.5a1.5 1.5 0 0 0 1.5-1.5V15M12 15.25v-11M7.75 8.5 12 4.25l4.25 4.25",
  settings: `M7 5h10a3.25 3.25 0 0 1 0 6.5H7A3.25 3.25 0 0 1 7 5zM7 12.75h10a3.25 3.25 0 0 1 0 6.5H7a3.25 3.25 0 0 1 0-6.5z${circle(17, 8.25, 0.9)}${circle(7, 16, 0.9)}`,
  more: `${circle(5.75, 12, 1)}${circle(12, 12, 1)}${circle(18.25, 12, 1)}`,

  // Actions
  filter: `M3.75 8h8.5M17.25 8h3M3.75 16h3M11.75 16h8.5${circle(14.75, 8, 2.5)}${circle(9.25, 16, 2.5)}`,
  search: `${circle(10.75, 10.75, 6.25)}M15.5 15.5l4.75 4.75`,
  calendar:
    "M5.25 5.5h13.5a1.25 1.25 0 0 1 1.25 1.25v12a1.25 1.25 0 0 1-1.25 1.25H5.25A1.25 1.25 0 0 1 4 18.75v-12A1.25 1.25 0 0 1 5.25 5.5zM4 10h16M8.25 3.5v4M15.75 3.5v4",
  close: "M6.25 6.25l11.5 11.5M17.75 6.25l-11.5 11.5",
  plus: "M12 5v14M5 12h14",
  check: "M5 12.75l4.5 4.5L19 7.5",
  "chevron-left": "M14.75 5.5 8.25 12l6.5 6.5",
  "chevron-right": "M9.25 5.5l6.5 6.5-6.5 6.5",
  "chevron-down": "M5.5 9.25l6.5 6.5 6.5-6.5",
  "arrow-up": "M12 19.25V5M6 10.75 12 4.75l6 6",
  "arrow-down": "M12 4.75V19M6 13.25l6 6 6-6",
  download: "M12 4.25v11.5M7.5 11.5l4.5 4.5 4.5-4.5M4.5 20h15",
  trash: "M4.5 7h15M9.25 7V4.5h5.5V7M6.5 7l.85 12.75h9.3L17.5 7M10.25 10.75v5.25M13.75 10.75v5.25",
  retry: "M19.25 12a7.25 7.25 0 1 1-2.1-5.1M19.5 3.75v4.5H15",
  eye: `M2.75 12S6 5.75 12 5.75 21.25 12 21.25 12 18 18.25 12 18.25 2.75 12 2.75 12z${circle(12, 12, 2.75)}`,
  "eye-off": `M2.75 12S6 5.75 12 5.75 21.25 12 21.25 12 18 18.25 12 18.25 2.75 12 2.75 12z${circle(12, 12, 2.75)}M4.5 4.5l15 15`,
  "sign-out":
    "M10 4.5H6A1.5 1.5 0 0 0 4.5 6v12A1.5 1.5 0 0 0 6 19.5h4M15.25 8l4 4-4 4M19 12H9.5",
  key: `${circle(8, 16, 3.75)}M10.75 13.25 19.75 4.25M15.75 8.25l2.5 2.5`,
  sun: `${circle(12, 12, 3.75)}M12 3v2M12 19v2M3 12h2M19 12h2M5.65 5.65l1.4 1.4M16.95 16.95l1.4 1.4M5.65 18.35l1.4-1.4M16.95 7.05l1.4-1.4`,
  moon: "M19.75 14.1A8 8 0 0 1 9.9 4.25a8 8 0 1 0 9.85 9.85z",
  device: "M8.5 3.5h7A1.5 1.5 0 0 1 17 5v14a1.5 1.5 0 0 1-1.5 1.5h-7A1.5 1.5 0 0 1 7 19V5a1.5 1.5 0 0 1 1.5-1.5zM10.75 17.5h2.5",

  chart: "M4 4.5v13.75a1.25 1.25 0 0 0 1.25 1.25H20M7.75 14.5l3.75-4.25 3 2.75 4.75-6",

  // Messages
  alert: "M12 4.25 21 19.5H3zM12 10v4.25M12 16.9v.1",
  info: `${circle(12, 12, 8.25)}M12 11v5M12 7.9v.1`,
  file: "M6 3.75h8l4.25 4.25v12.25H6zM14 3.75V8h4.25",
  lock: "M6.5 10.5h11A1.25 1.25 0 0 1 18.75 11.75v7A1.25 1.25 0 0 1 17.5 20h-11a1.25 1.25 0 0 1-1.25-1.25v-7A1.25 1.25 0 0 1 6.5 10.5zM8.25 10.5V7.75a3.75 3.75 0 0 1 7.5 0v2.75",

  // Lead statuses; drawn larger, because they are shown at 14 px
  "status-keladi": "M4 13l5 5L20 6.5",
  "status-oylayapti": "M8 8.75a4 4 0 1 1 5.75 3.6c-1.2.6-1.75 1.35-1.75 2.65M12 19.4v.1",
  "status-kotarmadi": "M3.5 8.5l7.5 7.5 9.5-9.5M20.5 13V6.5H14",
  "status-rad_etdi": "M5.5 5.5l13 13M18.5 5.5l-13 13",
  "status-raqam_yoq": `${circle(12, 12, 8)}M6.5 17.5l11-11`,
  "status-none": circle(12, 12, 7.5),
} as const;

export type IconName = keyof typeof shapes;

interface IconProps {
  name: IconName;
  /** Size and colour; 20 px by default. */
  className?: string;
  /** Only the status glyphs use a heavier line. */
  strokeWidth?: number;
}

/** Always decorative: the text beside it or the `aria-label` of its button carries the meaning. */
export function Icon({ name, className = "size-5", strokeWidth = 1.75 }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={`shrink-0 ${className}`}
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={shapes[name]} />
    </svg>
  );
}
