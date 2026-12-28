import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { HorizontalBars } from "@/components/charts/HorizontalBars";
import { Card } from "@/components/ui/Card";
import { QueryView } from "@/components/ui/states";
import { useFilters } from "@/hooks/useFilters";
import { useOpenLink } from "@/hooks/useOpenLink";
import { t } from "@/i18n";
import { FILTER_FIELDS, UNKNOWN_ID } from "@/lib/filters";

/** What can be wrong with a card, and the list with exactly these leads. No list can be narrowed by the phone. */
const DEFECTS = [
  { key: "no_valid_phone", list: null },
  { key: "without_course", list: { course_id: String(UNKNOWN_ID) } },
  { key: "without_district", list: { district_id: String(UNKNOWN_ID) } },
  { key: "unrecognized", list: { unrecognized: "true" } },
  { key: "duplicates", list: { duplicates: "true" } },
] as const;

/** How far the figures above can be trusted: what the cards of the period lack (TZ 4.7). */
export function DataQuality() {
  const { queryString } = useFilters(FILTER_FIELDS);
  const link = useOpenLink();
  const query = useApiQuery<Schema<"Quality">>(`/api/quality?${queryString}`);
  const defects = query.data?.defects;
  return (
    <Card title={t("home.quality")} note={defects && t("home.quality_of", { count: defects.cards })}>
      <QueryView query={query}>
        {({ defects: found }) =>
          found && DEFECTS.some(({ key }) => found[key].count > 0) ? (
            <HorizontalBars
              label={t("home.quality")}
              showShare
              total={found.cards}
              items={DEFECTS.map(({ key, list }) => ({
                key,
                name: t(`home.quality.${key}`),
                value: found[key].count,
                to: list && found[key].count > 0 ? link("/lidlar", list) : undefined,
              }))}
            />
          ) : (
            <p className="text-ink-2">{t("home.quality_perfect")}</p>
          )
        }
      </QueryView>
    </Card>
  );
}
