import type { Schema } from "@/api/types";
import { Card } from "@/components/ui/Card";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { useIsWide } from "@/hooks/useMediaQuery";
import { t } from "@/i18n";
import { formatMoney, formatNumber, formatPercent } from "@/lib/format";

type Campaign = Schema<"Campaign">;

const amount = (sum: string | null) => (sum === null ? null : Number(sum));

/** Sums of different currencies cannot be put in an order, so `hasOneCurrency` decides whether these columns sort. */
const columnsFor = (hasOneCurrency: boolean): Column<Campaign>[] => [
  { key: "campaign", header: t("ads.campaign"), cell: ({ campaign }) => campaign },
  {
    key: "spend",
    header: t("ads.spend"),
    align: "end",
    cell: ({ spend, currency }) => formatMoney(spend, currency),
    sortValue: hasOneCurrency ? ({ spend }) => amount(spend) : undefined,
    phone: "aside",
  },
  {
    key: "per_reported_lead",
    header: t("ads.per_reported_lead"),
    align: "end",
    cell: ({ per_reported_lead, currency }) => formatMoney(per_reported_lead, currency),
    sortValue: hasOneCurrency ? ({ per_reported_lead }) => amount(per_reported_lead) : undefined,
  },
  {
    key: "reported_leads",
    header: t("ads.reported_leads"),
    align: "end",
    cell: ({ reported_leads }) => formatNumber(reported_leads),
    sortValue: ({ reported_leads }) => reported_leads,
    phone: "more",
  },
  {
    key: "impressions",
    header: t("ads.impressions"),
    align: "end",
    cell: ({ impressions }) => formatNumber(impressions),
    sortValue: ({ impressions }) => impressions,
    phone: "more",
  },
  {
    key: "clicks",
    header: t("ads.clicks"),
    align: "end",
    cell: ({ clicks }) => formatNumber(clicks),
    sortValue: ({ clicks }) => clicks,
    phone: "more",
  },
  {
    key: "click_rate",
    header: t("ads.click_rate"),
    align: "end",
    cell: ({ click_rate }) => formatPercent(click_rate),
    sortValue: ({ click_rate }) => click_rate,
    phone: "more",
  },
];

/** Which advert brings people cheaply. The server lists the most expensive first, currency by currency. */
export function Campaigns({ campaigns }: { campaigns: readonly Campaign[] }) {
  const isWide = useIsWide();
  const hasOneCurrency = new Set(campaigns.map(({ currency }) => currency)).size === 1;
  return (
    <Card title={t("ads.campaigns")} note={t("ads.campaigns_note")} flush>
      <DataTable
        caption={t("ads.campaigns")}
        // Seven columns: with the usual distance between them the names would break in two
        isCompact={isWide}
        columns={columnsFor(hasOneCurrency)}
        rows={campaigns}
        rowKey={({ campaign, currency }) => `${currency} ${campaign}`}
        initialSort={hasOneCurrency ? { key: "spend", descending: true } : undefined}
      />
    </Card>
  );
}
