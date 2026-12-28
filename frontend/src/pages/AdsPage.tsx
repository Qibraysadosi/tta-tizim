import { useApiQuery } from "@/api/query";
import { FilterBar } from "@/components/filters/FilterBar";
import { Page } from "@/components/layout/Page";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { LoadingCard, QueryCards } from "@/components/ui/states";
import { useFilters } from "@/hooks/useFilters";
import { t } from "@/i18n";
import { formatPeriod } from "@/lib/format";
import { Campaigns } from "./ads/Campaigns";
import { NoPrices } from "./ads/NoPrices";
import { type Ads, isCovered } from "./ads/prices";
import { PriceTiles } from "./ads/PriceTiles";
import { SpendCards } from "./ads/SpendCards";

/** Advertising reports know neither districts nor operators, so these filters are not offered here (QARORLAR 26). */
const FIELDS = ["course", "source"] as const;

/** How many people the money for advertising brought and what one of them cost (TZ 1.1 question 5, 4.8 page 9). */
export default function AdsPage() {
  const filters = useFilters(FIELDS);
  const query = useApiQuery<Ads>(`/api/ads?${filters.queryString}`);
  return (
    <Page title={t("nav.ads")}>
      <FilterBar fields={FIELDS} />
      <StaleBanner kinds={["ads"]} />
      <QueryCards query={query}>
        {(ads) => {
          // The reason belongs to the filters it was asked with, not to those that are loading
          if (ads.summary.reason && query.isPlaceholderData) return <LoadingCard />;
          if (ads.summary.reason) return <NoPrices reason={ads.summary.reason} filters={filters} />;
          return (
            <div className="flex flex-col gap-3 lg:gap-5">
              <Coverage {...ads} />
              <PriceTiles ads={ads} />
              <SpendCards ads={ads} />
              <Campaigns campaigns={ads.campaigns} />
            </div>
          );
        }}
      </QueryCards>
    </Page>
  );
}

/**
 * Reports and leads usually end yesterday, or on different days, and sometimes the report of a week was never uploaded.
 * Then every figure below is about fewer days.
 */
function Coverage({ summary, period }: Pick<Ads, "summary" | "period">) {
  const { first_day: first, last_day: last, gaps } = summary;
  if (!first || !last || isCovered(summary, period)) return null;
  const isShorter = first !== period.first_day || last !== period.last_day;
  const missing = gaps.map((gap) => formatPeriod(gap.first_day, gap.last_day)).join(", ");
  return (
    <p className="px-4 text-small text-ink-2 lg:px-1">
      {[isShorter && t("ads.covered", { days: formatPeriod(first, last) }), missing && t("ads.gaps", { days: missing })]
        .filter(Boolean)
        .join(" ")}
    </p>
  );
}
