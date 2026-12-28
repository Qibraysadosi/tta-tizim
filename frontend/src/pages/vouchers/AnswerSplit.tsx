import { t } from "@/i18n";
import { cx } from "@/lib/cx";

interface AnswerSplitProps {
  found: number;
  toCheck: number;
  /** Others of the found ones for whom several people fitted equally well. */
  several: number;
  notFound: number;
}

/** "Bor" as well, only paler: somebody is there, but which of them it is, nobody knows. */
export const SEVERAL_COLOUR = "bg-keladi opacity-40";

/**
 * How much of "bor" is certain, as one line. Its colours are explained by the squares of the figures above it, and the
 * pale one by the sentence below.
 */
export function AnswerSplit({ found, toCheck, several, notFound }: AnswerSplitProps) {
  const sure = found - toCheck - several;
  const parts = [
    { key: "sure", count: sure, colour: "bg-keladi" },
    { key: "several", count: several, colour: SEVERAL_COLOUR },
    { key: "check", count: toCheck, colour: "bg-oylayapti" },
    { key: "not_found", count: notFound, colour: "bg-rad-etdi" },
  ];
  return (
    <div
      role="img"
      aria-label={t("vouchers.split", { sure, several, check: toCheck, not_found: notFound })}
      className="flex h-2.5 gap-0.5 overflow-hidden rounded-mark bg-sunken"
    >
      {parts
        .filter(({ count }) => count > 0)
        .map(({ key, count, colour }) => (
          <span
            key={key}
            className={cx("min-w-[3px] basis-0 rounded-[1px]", colour)}
            style={{ flexGrow: count }}
          />
        ))}
    </div>
  );
}
