import { t } from "@/i18n";

interface AnswerSplitProps {
  found: number;
  toCheck: number;
  notFound: number;
}

/** How much of "bor" is certain, as one line. Its colours are explained by the squares of the figures above it. */
export function AnswerSplit({ found, toCheck, notFound }: AnswerSplitProps) {
  const parts = [
    { key: "sure", count: found - toCheck, colour: "var(--keladi)" },
    { key: "check", count: toCheck, colour: "var(--oylayapti)" },
    { key: "not_found", count: notFound, colour: "var(--rad-etdi)" },
  ];
  return (
    <div
      role="img"
      aria-label={t("vouchers.split", { sure: found - toCheck, check: toCheck, not_found: notFound })}
      className="flex h-2.5 gap-0.5 overflow-hidden rounded-mark bg-sunken"
    >
      {parts
        .filter(({ count }) => count > 0)
        .map(({ key, count, colour }) => (
          <span
            key={key}
            className="min-w-[3px] basis-0 rounded-[1px]"
            style={{ flexGrow: count, backgroundColor: colour }}
          />
        ))}
    </div>
  );
}
