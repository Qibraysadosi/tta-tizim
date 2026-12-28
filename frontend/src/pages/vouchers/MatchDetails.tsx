import { Link } from "react-router-dom";
import type { Schema } from "@/api/types";
import { CitizenFacts, Fact, Phones, SideBySide } from "@/components/match/Comparison";
import { explainMatch, marksOf, type Match, ruleLabel, type Rules } from "@/components/match/explain";
import { AnswerBadge, MarkBadges } from "@/components/match/MatchBadges";
import { buttonClass } from "@/components/ui/button-class";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { formatDateTime } from "@/lib/format";
import { coursesOf, type MatchRow } from "./person";

interface MatchDetailsProps {
  subject: Schema<"MatchSubject">;
  row: MatchRow;
  match: Match;
  rules: Rules;
}

/** Everything behind one answer: why, both people side by side, and what the voucher system says about the found one. */
export function MatchDetails({ subject, row, match, rules }: MatchDetailsProps) {
  const { citizen } = match;
  return (
    <div className="space-y-5 px-4 py-4 sm:px-5">
      <section>
        <div className="flex flex-wrap items-center gap-1.5">
          <AnswerBadge match={match} />
          <MarkBadges marks={marksOf(match)} />
        </div>
        {explainMatch(match, rules).map((sentence, index) => (
          <p key={sentence} className="mt-2 text-ink-2">
            {index === 0 && match.rule && <span className="font-semibold text-ink">{ruleLabel(match.rule)}. </span>}
            {sentence}
          </p>
        ))}
      </section>

      {citizen && <SideBySide title={t(`vouchers.side.${subject}`)} person={row} match={match} citizen={citizen} />}
      {citizen && <CitizenFacts citizen={citizen} />}

      <section className={cx(citizen && "border-t border-rule pt-4")}>
        <dl className="space-y-1.5">
          {!citizen && (
            <>
              <Fact label={t("vouchers.column.phone")} value={<Phones numbers={row.phones} />} />
              <Fact label={t("vouchers.column.course")} value={coursesOf(row)} />
            </>
          )}
          {row.received_at && <Fact label={t("vouchers.fact.received")} value={formatDateTime(row.received_at)} />}
          {row.place && (
            <Fact
              label={t("vouchers.fact.place")}
              value={t("vouchers.fact.place_value", { sheet: row.place.sheet_name, row: row.place.row_number })}
            />
          )}
          {row.place?.note && <Fact label={t("vouchers.fact.note")} value={row.place.note} />}
        </dl>
        {subject === "leads" && (
          <Link to={`/lidlar/${row.id}`} className={buttonClass("secondary", "mt-4 w-full")}>
            {t("vouchers.open_lead")}
          </Link>
        )}
      </section>
    </div>
  );
}
