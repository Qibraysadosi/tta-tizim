import { useState } from "react";
import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { HorizontalBars } from "@/components/charts/HorizontalBars";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { QueryView } from "@/components/ui/states";
import { useFilteredLink, useFilters } from "@/hooks/useFilters";
import { t } from "@/i18n";
import { FILTER_FIELDS } from "@/lib/filters";
import { SHOWN, topItems } from "./describe";

const TITLES = { course: t("home.courses"), district: t("home.districts") };

/** Which courses people choose, or which districts they come from (TZ 1.1, question 1). */
export function TopGroups({ by }: { by: "course" | "district" }) {
  const { queryString, ids } = useFilters(FILTER_FIELDS);
  const link = useFilteredLink();
  const query = useApiQuery<Schema<"Funnel">>(`/api/funnel?${queryString}&group_by=${by}`);
  const [isAllWanted, setAllWanted] = useState(false);
  // One chosen course needs no comparison: it would be a single bar of 100%
  if (ids[by].length === 1) return null;
  const folding = t(isAllWanted ? "home.top_only" : "filter.all");
  return (
    <Card
      title={TITLES[by]}
      actions={
        <Button
          variant="ghost"
          className="-mr-3 px-3 text-small"
          aria-expanded={isAllWanted}
          // Two cards stand side by side: heard alone, "Hammasi" does not say all of what
          aria-label={`${folding}: ${TITLES[by]}`}
          onClick={() => setAllWanted(!isAllWanted)}
        >
          {folding}
        </Button>
      }
    >
      <QueryView query={query}>
        {({ groups }) => (
          <HorizontalBars
            label={TITLES[by]}
            showShare
            items={topItems(
              groups,
              by,
              (id) => link("/lidlar", { [`${by}_id`]: String(id) }),
              isAllWanted ? groups.length : SHOWN,
            )}
          />
        )}
      </QueryView>
    </Card>
  );
}
