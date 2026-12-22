import { Link } from "react-router-dom";
import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { HorizontalBars } from "@/components/charts/HorizontalBars";
import { buttonClass } from "@/components/ui/button-class";
import { Card } from "@/components/ui/Card";
import { QueryView } from "@/components/ui/states";
import { useFilteredLink, useFilters } from "@/hooks/useFilters";
import { t } from "@/i18n";
import { FILTER_FIELDS } from "@/lib/filters";
import { topItems } from "./describe";

const TITLES = { course: t("home.courses"), district: t("home.districts") };

/** Which courses people choose, or which districts they come from (TZ 1.1, question 1). */
export function TopGroups({ by }: { by: "course" | "district" }) {
  const { queryString, ids } = useFilters(FILTER_FIELDS);
  const link = useFilteredLink();
  const query = useApiQuery<Schema<"Funnel">>(`/api/funnel?${queryString}&group_by=${by}`);
  // One chosen course needs no comparison: it would be a single bar of 100%
  if (ids[by].length === 1) return null;
  return (
    <Card
      title={TITLES[by]}
      actions={
        <Link to={link("/voronka", { group_by: by })} className={buttonClass("ghost", "-mr-3 px-3 text-small")}>
          {t("filter.all")}
        </Link>
      }
    >
      <QueryView query={query}>
        {({ groups }) => (
          <HorizontalBars
            label={TITLES[by]}
            showShare
            items={topItems(groups, by, (id) => link("/lidlar", { [`${by}_id`]: String(id) }))}
          />
        )}
      </QueryView>
    </Card>
  );
}
