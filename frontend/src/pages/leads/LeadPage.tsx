import type { ReactNode } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { ApiError } from "@/api/errors";
import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { Page } from "@/components/layout/Page";
import { StatusBadge } from "@/components/ui/Badge";
import { buttonClass } from "@/components/ui/button-class";
import { Card } from "@/components/ui/Card";
import { DataTable, type Column as TableColumn } from "@/components/ui/DataTable";
import { EmptyState, QueryCards } from "@/components/ui/states";
import { useCan } from "@/hooks/useAuth";
import { t } from "@/i18n";
import { EMPTY, formatDateTime } from "@/lib/format";
import { describeEntry, describeMoment } from "./describe";
import { History } from "./History";
import { LeadSummary } from "./LeadSummary";
import { VoucherAnswer } from "./VoucherAnswer";

type LeadDetail = Schema<"LeadDetail">;

/** Everything that is known about one lead. The address keeps the filters of the list it was opened from. */
export default function LeadPage() {
  const { id = "" } = useParams();
  const { search } = useLocation();
  const isNumber = /^[1-9]\d{0,8}$/.test(id);
  const query = useApiQuery<LeadDetail>(`/api/leads/${id}`, { enabled: isNumber });
  const isMissing = !isNumber || (query.error instanceof ApiError && query.error.status === 404);
  const list = `/lidlar${search}`;

  return (
    <Page title={isMissing ? t("leads.missing") : titleOf(query.data)} backTo={list}>
      {isMissing ? <MissingLead list={list} /> : <QueryCards query={query}>{(detail) => <Content detail={detail} />}</QueryCards>}
    </Page>
  );
}

function titleOf(detail: LeadDetail | undefined): string {
  if (!detail) return t("leads.card");
  if (detail.parse_state === "unrecognized") return t("leads.unrecognized");
  return detail.lead.full_name ?? t("leads.no_name");
}

function MissingLead({ list }: { list: string }) {
  const canSeeAll = useCan()("all:view");
  return (
    <Card>
      <EmptyState
        icon="search"
        text={t(canSeeAll ? "leads.missing.text" : "leads.missing.own")}
        action={
          <Link to={list} className={buttonClass("primary")}>
            {t("leads.to_list")}
          </Link>
        }
      />
    </Card>
  );
}

function Content({ detail }: { detail: LeadDetail }) {
  const text = (
    <Card title={t("leads.card_text")} className="max-lg:order-last">
      <p className="whitespace-pre-wrap">{detail.raw_text}</p>
    </Card>
  );
  if (detail.parse_state === "unrecognized") {
    return (
      <Columns>
        <Card>
          <p>{t("leads.unrecognized.text")}</p>
          <p className="mt-2 text-small text-ink-3">
            {detail.lead.source.name}, {describeMoment(detail.lead.received_at)}
          </p>
        </Card>
        {text}
      </Columns>
    );
  }
  return (
    <Columns>
      <Column>
        <LeadSummary detail={detail} />
        <History detail={detail} />
        {text}
      </Column>
      <Column>
        <VoucherAnswer detail={detail} />
        {detail.other_applications.length > 0 && <OtherApplications items={detail.other_applications} />}
      </Column>
    </Columns>
  );
}

/** On a phone the first card joins the title bar: two hairlines on top of each other would look like a mistake. */
const Columns = ({ children }: { children: ReactNode }) => (
  <div className="flex flex-col gap-3 max-lg:-mt-px lg:grid lg:grid-cols-2 lg:items-start lg:gap-5">{children}</div>
);

/** Only on the wide layout; a phone has one column with the cards of both, the text of the card at its end. */
const Column = ({ children }: { children: ReactNode }) => (
  <div className="contents lg:flex lg:flex-col lg:gap-5">{children}</div>
);

const APPLICATION_COLUMNS: TableColumn<Schema<"OtherApplication">>[] = [
  {
    key: "course",
    header: t("leads.course"),
    cell: ({ course, raw_course }) => describeEntry(course, raw_course) ?? EMPTY,
  },
  { key: "status", header: t("leads.status"), cell: ({ status }) => <StatusBadge status={status} />, phone: "aside" },
  {
    key: "received",
    header: t("leads.received"),
    cell: ({ received_at }) => formatDateTime(received_at),
    align: "end",
    phone: "line",
  },
];

/** One person often applies several times; the calls about the other applications explain a lot about this one. */
function OtherApplications({ items }: { items: LeadDetail["other_applications"] }) {
  const { search } = useLocation();
  return (
    <Card title={t("leads.other_applications")} flush>
      <DataTable
        caption={t("leads.other_applications")}
        columns={APPLICATION_COLUMNS}
        rows={items}
        rowKey={({ id }) => id}
        rowLink={({ id }) => `/lidlar/${id}${search}`}
      />
    </Card>
  );
}
