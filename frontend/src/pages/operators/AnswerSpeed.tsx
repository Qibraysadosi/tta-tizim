import type { Schema } from "@/api/types";
import { Card } from "@/components/ui/Card";
import { t } from "@/i18n";
import { formatDuration, formatWorkTime } from "@/lib/format";

const MEASURES = ["average", "median", "p90"] as const;

/**
 * How soon people were called back. The working hours say how fast the operator was, the calendar says how long the
 * person really waited.
 */
export function AnswerSpeed({ response, of }: { response: Schema<"ResponseTimes">; of: "operator" | "everybody" }) {
  if (response.leads === 0) return null;
  return (
    <Card title={t("operators.speed")} note={t(`operators.speed_of_${of}`, { count: response.leads })}>
      <table className="w-full">
        <thead>
          <tr className="align-bottom text-small text-ink-3">
            <td />
            <th scope="col" className="pb-1.5 pl-3 pr-0 text-right font-medium">
              {t("operators.speed.working")}
            </th>
            <th scope="col" className="pb-1.5 pl-3 pr-0 text-right font-medium">
              {t("operators.speed.calendar")}
            </th>
          </tr>
        </thead>
        <tbody>
          {MEASURES.map((measure) => (
            <tr key={measure} className="border-t border-rule">
              <th scope="row" className="py-2 pl-0 text-left text-small font-normal text-ink-2">
                {t(`operators.speed.${measure}`)}
              </th>
              <td className="whitespace-nowrap py-2 pl-3 pr-0 text-right text-small font-semibold">
                {formatWorkTime(response.working[measure])}
              </td>
              <td className="whitespace-nowrap py-2 pl-3 pr-0 text-right text-small">
                {formatDuration(response.calendar[measure])}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}
