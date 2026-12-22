import { StackedBars } from "@/components/charts/StackedBars";
import { Card } from "@/components/ui/Card";
import { t } from "@/i18n";
import { formatMoney } from "@/lib/format";
import { type Ads, isComparable, isCovered } from "./prices";

/** The money itself and its days. Every currency has a card of its own, because it needs its own scale. */
export function SpendCards({ ads }: { ads: Ads }) {
  const { summary, previous, period, previous_period, days } = ads;
  // Half a month against a whole one would look like saving
  const hasBefore = isComparable(ads) && isCovered(summary, period) && isCovered(previous, previous_period);
  // One bar would say no more than the sum above it
  const hasChart = days.length > 1;

  return summary.costs.map(({ currency, spend }) => {
    const before = previous.costs.find((cost) => cost.currency === currency);
    return (
      <Card
        key={currency}
        title={t("ads.spend")}
        note={hasBefore && before && t("ads.before", { sum: formatMoney(before.spend, currency) })}
        actions={<p className="text-figure-sm font-semibold tracking-tight lg:pt-1.5">{formatMoney(spend, currency)}</p>}
        flush={!hasChart}
      >
        {hasChart && (
          <StackedBars
            label={t("ads.spend_by_day")}
            series={[{ key: "spend", name: t("ads.spend") }]}
            points={days.map(({ day, spend: amounts }) => {
              const amount = amounts[currency] ?? null;
              return { x: day, values: { spend: amount === null ? null : Number(amount) } };
            })}
            format={(value) => formatMoney(value, currency)}
          />
        )}
      </Card>
    );
  });
}
