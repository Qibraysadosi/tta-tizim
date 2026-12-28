import { StatTile, TileGrid } from "@/components/ui/StatTile";
import { t } from "@/i18n";
import { moneyParts } from "@/lib/format";
import {
  type Ads,
  describeDoubts,
  describePeople,
  isComparable,
  otherCurrencies,
  type Price,
  priceChange,
} from "./prices";

/** What one person cost. The first figure is the one the owner judges advertising by (TZ 2.6). */
export function PriceTiles({ ads }: { ads: Ads }) {
  const { summary, previous, leads } = ads;
  const [main] = summary.costs;
  if (!main) return null;
  // With a second currency the first is only a part of the price: "20% arzon" could stand above a person who cost more.
  const isWhole = summary.costs.length === 1 && previous.costs.length === 1;
  const before =
    isWhole && isComparable(ads) ? previous.costs.find(({ currency }) => currency === main.currency) : undefined;

  const tile = (price: Price, warning: string | null = null) => {
    const others = otherCurrencies(summary.costs, price);
    return {
      label: t(`ads.${price}`),
      ...moneyParts(main[price], main.currency),
      note: (
        <>
          {others && <p className="font-medium text-ink-2">{others}</p>}
          <p>{describePeople(leads, price)}</p>
          {warning && <p>{warning}</p>}
        </>
      ),
      // Whoever has to be checked first makes a comparison of the price pointless.
      delta: warning
        ? undefined
        : ({ value: priceChange(main[price], before?.[price]), kind: "price", goodWhen: "down" } as const),
    };
  };

  return (
    <TileGrid>
      <StatTile size="lead" {...tile("per_keladi")} />
      <StatTile {...tile("per_lead")} />
      <StatTile {...tile("per_voucher", describeDoubts(leads))} />
    </TileGrid>
  );
}
