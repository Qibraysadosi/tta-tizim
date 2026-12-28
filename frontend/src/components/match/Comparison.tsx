import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import type { Schema } from "@/api/types";
import { Icon } from "@/components/ui/icons";
import { PhoneLink } from "@/components/ui/PhoneLink";
import { useOpenLink } from "@/hooks/useOpenLink";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { EMPTY, formatDay } from "@/lib/format";
import type { Match } from "./explain";

type Citizen = Schema<"Citizen">;

/** The person we looked for, as far as it can be compared. */
type Person = Pick<Schema<"MatchRow">, "full_name" | "raw_name" | "phones" | "courses" | "raw_course">;

interface Verdict {
  isSame: boolean;
  text: string;
}

const same: Verdict = { isSame: true, text: t("vouchers.same") };
const other: Verdict = { isSame: false, text: t("vouchers.other") };

/** How the names compare. The mark "tekshirib ko'ring" may have another reason: the phone (Q2b and Q3). */
function compareNames({ rule, to_check: toCheck, similarity }: Match): Verdict {
  if (toCheck && (rule === "Q1" || rule === "Q2a")) return { isSame: false, text: t("vouchers.alike") };
  if (rule === "Q1") return same;
  // Only a full name has a likeness, see `explainMatch`
  if (rule === "Q3" && similarity !== null) return { isSame: false, text: t("vouchers.other.surname") };
  return { isSame: true, text: t("vouchers.same.first_name") };
}

function comparePhones({ has_same_phone: isSame }: Match, person: Person, citizen: Citizen): Verdict | null {
  if (isSame) return same;
  return person.phones.length > 0 && citizen.phones.length > 0 ? other : null;
}

function compareCourses(person: Person, { course }: Citizen): Verdict | null {
  if (!course || person.courses.length === 0) return null;
  return person.courses.some(({ id }) => id === course.id) ? same : other;
}

interface SideBySideProps {
  /** Heading of the left column: where our record comes from. */
  title: string;
  person: Person;
  match: Match;
  citizen: Citizen;
}

/** Both people next to each other: whether they are one person is seen without scrolling back and forth. */
export function SideBySide({ title, person, match, citizen }: SideBySideProps) {
  const lines: { label: string; verdict: Verdict | null; ours: ReactNode; theirs: ReactNode }[] = [
    {
      label: t("vouchers.column.name"),
      verdict: compareNames(match),
      ours: person.full_name ?? (person.raw_name || EMPTY),
      theirs: citizen.full_name || citizen.raw_name,
    },
    {
      label: t("vouchers.column.phone"),
      verdict: comparePhones(match, person, citizen),
      ours: <Phones numbers={person.phones} />,
      theirs: <Phones numbers={citizen.phones} />,
    },
    {
      label: t("vouchers.column.course"),
      verdict: compareCourses(person, citizen),
      ours: person.courses.map(({ name }) => name).join(", ") || person.raw_course || EMPTY,
      theirs: citizen.course?.name ?? citizen.raw_direction ?? EMPTY,
    },
  ];
  return (
    <table className="w-full table-fixed border-t border-rule">
      <thead>
        <tr className="text-left text-small text-ink-3">
          <th scope="col" className="pb-1 pl-0 pr-3 pt-3 font-medium">
            {title}
          </th>
          <th scope="col" className="px-0 pb-1 pt-3 font-medium">
            {t("vouchers.side.citizen")}
          </th>
        </tr>
      </thead>
      {lines.map(({ label, verdict, ours, theirs }) => (
        <tbody key={label} className="border-t border-rule align-top">
          <tr>
            <th colSpan={2} scope="rowgroup" className="px-0 pt-2 text-left text-small font-medium text-ink-3">
              <span className="flex items-center gap-2">
                {label}
                {verdict && <VerdictText {...verdict} isDoubtful={match.to_check} />}
              </span>
            </th>
          </tr>
          <tr>
            <td className="pb-2.5 pl-0 pr-3 pt-0.5">{ours}</td>
            <td className="px-0 pb-2.5 pt-0.5">{theirs}</td>
          </tr>
        </tbody>
      ))}
    </table>
  );
}

/** A difference is a warning only in an answer that is to be checked: the same person may well have two numbers. */
function VerdictText({ isSame, text, isDoubtful }: Verdict & { isDoubtful: boolean }) {
  const isWarning = !isSame && isDoubtful;
  return (
    <span className={cx("flex items-center gap-1", isSame ? "text-success" : isWarning ? "text-warn" : "text-ink-2")}>
      {(isSame || isWarning) && <Icon name={isSame ? "check" : "alert"} className="size-3.5" strokeWidth={2.25} />}
      {text}
    </span>
  );
}

export function Phones({ numbers }: { numbers: readonly string[] }) {
  if (numbers.length === 0) return <>{EMPTY}</>;
  return (
    <ul className="space-y-3">
      {numbers.map((number, index) => (
        <li key={index}>
          <PhoneLink number={number} />
        </li>
      ))}
    </ul>
  );
}

/** A name and its value, which begins where the right column of `SideBySide` begins. */
export function Fact({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="flex">
      <dt className="w-1/2 shrink-0 pr-3 text-ink-3">{label}</dt>
      <dd className="min-w-0 flex-1">{value ?? EMPTY}</dd>
    </div>
  );
}

/** What the voucher system says about the person found. */
export function CitizenFacts({ citizen }: { citizen: Citizen }) {
  const link = useOpenLink();
  const { district, raw_district, institution, status, raw_status, added_on, voucher_on, group } = citizen;
  // "Boshqa holat" says nothing, the words of the system itself do
  const state = status && status !== "boshqa" ? t(`match.status.${status}`) : raw_status;
  const facts: [label: string, value: ReactNode][] = [
    [t("vouchers.fact.status"), state],
    [t("vouchers.fact.voucher_on"), formatDay(voucher_on)],
    [t("vouchers.fact.added_on"), formatDay(added_on)],
    [t("vouchers.fact.district"), district?.name ?? raw_district],
    [t("vouchers.fact.institution"), institution],
  ];
  if (group) {
    const name = link("/guruhlar") ? (
      <Link
        to={`/guruhlar/${group.id}`}
        className="-my-3 inline-block py-3 font-medium text-accent underline underline-offset-2"
      >
        {group.code}
      </Link>
    ) : (
      group.code
    );
    facts.push([t("vouchers.fact.group"), name]);
  }
  return (
    <dl className="space-y-1.5 border-t border-rule pt-4">
      {facts.map(([label, value]) => (
        <Fact key={label} label={label} value={value} />
      ))}
    </dl>
  );
}
