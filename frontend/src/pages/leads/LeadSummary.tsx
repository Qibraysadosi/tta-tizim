import type { Schema } from "@/api/types";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/icons";
import { PhoneLink } from "@/components/ui/PhoneLink";
import { t } from "@/i18n";
import { describeEntry, describeMoment } from "./describe";
import { Facts } from "./Facts";
import { LeadBadge } from "./LeadTable";

type LeadDetail = Schema<"LeadDetail">;

/** Who the person is, what they want and where things stand: everything needed for a call. */
export function LeadSummary({ detail }: { detail: LeadDetail }) {
  const { lead, phones, extra_courses: extraCourses, status_at: statusAt } = detail;
  const course = describeEntry(lead.course, lead.raw_course);
  const district = describeEntry(lead.district, lead.raw_district);
  // Who set the status and when; for a lead that nobody has called the badge or the history says so
  const by = [
    lead.operator?.name,
    lead.is_processed && lead.status === null && t("leads.only_comment"),
    statusAt && describeMoment(statusAt),
  ].filter(Boolean);

  return (
    <Card>
      <div className="mb-4 mt-1 flex flex-wrap items-center gap-x-3 gap-y-1.5 lg:mt-2">
        <LeadBadge lead={lead} />
        {by.length > 0 && <p className="text-small text-ink-2">{by.join(", ")}</p>}
      </div>
      <Facts
        items={[
          [t("leads.phone"), <Phones key="phones" phones={phones} />],
          [
            t("leads.course"),
            <>
              {course ?? <Missing />}
              {extraCourses.length > 0 && (
                <span className="text-ink-2">
                  , {t("leads.also", { names: extraCourses.map(({ name }) => name).join(", ") })}
                </span>
              )}
            </>,
          ],
          [
            t("leads.district"),
            <>
              {district ?? <Missing />}
              {lead.district && <span className="text-ink-2">, {lead.district.region}</span>}
            </>,
          ],
          [t("leads.age"), <Age key="age" lead={lead} />],
        ]}
      />
    </Card>
  );
}

const Missing = () => <span className="text-ink-3">{t("leads.not_written")}</span>;

/** Whether the courses take somebody of this age (TZ 2.5). One that does not fit is a reason not to invite the person. */
function Age({ lead: { age, is_eligible: isEligible } }: { lead: LeadDetail["lead"] }) {
  if (age === null) return <Missing />;
  return (
    <span className="flex flex-wrap items-center gap-x-2">
      {age}
      {isEligible && <span className="text-small text-ink-3">{t("leads.age_fit")}</span>}
      {isEligible === false && (
        <span className="flex items-center gap-1 text-small font-medium text-warn">
          <Icon name="alert" className="size-3.5" strokeWidth={2.25} />
          {t("leads.age_not_fit")}
        </span>
      )}
    </span>
  );
}

function Phones({ phones }: { phones: LeadDetail["phones"] }) {
  if (phones.length === 0) return <Missing />;
  return (
    <ul className="space-y-3">
      {phones.map(({ number, is_primary: isPrimary, is_valid: isValid }) => (
        <li key={number}>
          <PhoneLink number={number} />
          {(!isValid || !isPrimary) && (
            <span className="text-small text-ink-3"> {t(isValid ? "leads.phone_extra" : "leads.phone_wrong")}</span>
          )}
        </li>
      ))}
    </ul>
  );
}
