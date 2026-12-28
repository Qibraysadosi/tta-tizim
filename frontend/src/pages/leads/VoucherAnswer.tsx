import type { Schema } from "@/api/types";
import { CitizenFacts, SideBySide } from "@/components/match/Comparison";
import { explainMatch, marksOf } from "@/components/match/explain";
import { AnswerBadge, MarkBadges } from "@/components/match/MatchBadges";
import { Card } from "@/components/ui/Card";
import { NoData } from "@/components/ui/states";
import { t } from "@/i18n";

/** Is this person in the voucher system, and why does the panel think so? */
export function VoucherAnswer({ detail }: { detail: Schema<"LeadDetail"> }) {
  const { lead, phones, extra_courses: extraCourses, match, rules } = detail;
  if (match === null) {
    return (
      <Card title={t("leads.voucher")}>
        <NoData source="voucher" />
      </Card>
    );
  }
  const person = {
    full_name: lead.full_name,
    raw_name: "",
    phones: phones.map(({ number }) => number),
    courses: lead.course ? [lead.course, ...extraCourses] : extraCourses,
    raw_course: lead.raw_course,
  };
  return (
    <Card
      title={t("leads.voucher")}
      actions={
        <span className="flex flex-wrap gap-1.5 lg:mt-2">
          <AnswerBadge match={match} />
          <MarkBadges marks={marksOf(match).filter((mark) => mark === "check")} />
        </span>
      }
    >
      <p>{explainMatch(match, rules).join(" ")}</p>
      {match.citizen && (
        <div className="mt-4 space-y-3">
          <SideBySide title={t("leads.on_card")} person={person} match={match} citizen={match.citizen} />
          <CitizenFacts citizen={match.citizen} />
        </div>
      )}
    </Card>
  );
}
