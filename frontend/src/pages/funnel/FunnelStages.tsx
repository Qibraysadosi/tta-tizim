import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { FunnelChart } from "@/components/charts/FunnelChart";
import { Card } from "@/components/ui/Card";
import { useFilteredLink } from "@/hooks/useFilters";
import { t } from "@/i18n";
import { biggestLoss, type Stage, type StageCode } from "./stages";

/** The six stages. The title is the answer itself: where most leads stopped. */
export function FunnelStages({ stages }: { stages: readonly Stage[] }) {
  const link = useFilteredLink();
  const loss = biggestLoss(stages);
  const isKnown = (code: StageCode) => stages.some(({ stage, count }) => stage === code && count !== null);
  const missing = [
    !isKnown("processed") && t("funnel.no_work"),
    !isKnown("voucher") && t("funnel.no_vouchers"),
  ].filter(Boolean);

  /** The stages count whoever reached a later one too, so the number of a mark can be smaller than its stage. */
  const noteOf = ({ stage, count, direct, to_check: toCheck }: Stage): ReactNode => {
    if (stage === "voucher" && toCheck) {
      return (
        <Link
          to={link("/vaucher", { result: "check" })}
          className="-my-2 inline-block py-2 font-medium text-accent underline underline-offset-2"
        >
          {t("funnel.to_check", { count: toCheck })}
        </Link>
      );
    }
    if (direct === null || direct === count) return undefined;
    if (stage === "processed") return t("funnel.processed_mark", { count: direct });
    if (stage === "keladi") return t("funnel.keladi_mark", { count: direct });
    return undefined;
  };

  return (
    <Card
      title={loss ? t(`funnel.loss.${loss.stage}`, { from: loss.from, lost: loss.lost }) : t("funnel.stages")}
      note={loss && t("funnel.loss.note")}
    >
      <FunnelChart
        label={t("funnel.stages")}
        stages={stages.map((stage, index) => {
          const studying = (stages[index - 1]?.count ?? 0) - (stage.count ?? 0);
          return {
            key: stage.stage,
            name: t(`funnel.stage.${stage.stage}`),
            value: stage.count,
            note: noteOf(stage),
            step: stage.stage === "finished" ? t("funnel.still_studying", { count: studying }) : undefined,
            isWeakest: stage.stage === loss?.stage,
          };
        })}
      />
      <p className="mt-4 text-small text-ink-3">{missing.join(" ") || t("funnel.explanation")}</p>
    </Card>
  );
}
