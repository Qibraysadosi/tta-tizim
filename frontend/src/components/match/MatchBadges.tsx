import { Badge } from "@/components/ui/Badge";
import { Icon } from "@/components/ui/icons";
import { t } from "@/i18n";
import { EMPTY } from "@/lib/format";
import type { Match, MatchMark } from "./explain";

/** "Bor" or "Yo'q"; a dash as long as there is no voucher list to compare with. */
export function AnswerBadge({ match }: { match: Pick<Match, "is_found"> | null }) {
  if (match === null) return <>{EMPTY}</>;
  return (
    <Badge tone={match.is_found ? "success" : "danger"}>
      {t(match.is_found ? "match.found" : "match.not_found")}
    </Badge>
  );
}

/** What is not certain about the answer. Only "Tekshirib ko'ring" asks for something, so only it is coloured. */
export function MarkBadges({ marks }: { marks: readonly MatchMark[] }) {
  return (
    <span className="flex flex-wrap gap-1.5">
      {marks.map((mark) => (
        <Badge key={mark} tone={mark === "check" ? "warn" : "neutral"}>
          {mark === "check" && <Icon name="alert" className="size-3.5" strokeWidth={2.25} />}
          {t(`match.${mark}`)}
        </Badge>
      ))}
    </span>
  );
}
