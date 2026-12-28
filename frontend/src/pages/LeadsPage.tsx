import { useMeta } from "@/api/meta";
import { useApiQuery } from "@/api/query";
import { filterOrder } from "@/api/reports";
import type { Schema } from "@/api/types";
import { FilterBar } from "@/components/filters/FilterBar";
import { Page } from "@/components/layout/Page";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ExcelButton } from "@/components/ui/ExcelButton";
import { Select } from "@/components/ui/fields";
import { ImportStrip, StripText } from "@/components/ui/ImportStrip";
import { Pagination } from "@/components/ui/Pagination";
import { SearchInput } from "@/components/ui/SearchInput";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { EmptyState, NoRows, QueryView } from "@/components/ui/states";
import { type ToggleChip, ToggleChips } from "@/components/ui/ToggleChips";
import { useCan } from "@/hooks/useAuth";
import { useFilters } from "@/hooks/useFilters";
import { patchParams, usePageParams } from "@/hooks/usePageParams";
import { t, tn } from "@/i18n";
import { countActive, FILTER_FIELDS } from "@/lib/filters";
import { LEAD_STATUSES } from "@/lib/statuses";
import { describeMoment } from "./leads/describe";
import { LeadTable } from "./leads/LeadTable";
import { chipParams, LEAD_CHIPS, type LeadChip, type LeadSearch, readSearch, searchOrder } from "./leads/search";

const PAGE_SIZE = 30;

/** Long enough to type the next letter: every search is a question to the server. */
const TYPING_PAUSE = 350;

const STATUS_COLOUR: Partial<Record<LeadChip, string>> = {
  keladi: "text-keladi-text",
  oylayapti: "text-oylayapti-text",
  kotarmadi: "text-kotarmadi-text",
  rad_etdi: "text-rad-etdi-text",
  raqam_yoq: "text-raqam-yoq-text",
  none: "text-holatsiz-text",
};

const CHIPS: readonly ToggleChip<LeadChip>[] = LEAD_CHIPS.map((value) => {
  const status = LEAD_STATUSES.find((code) => code === value);
  return status
    ? { value, label: t(`status.${status}`), icon: `status-${status}`, iconClass: STATUS_COLOUR[value] }
    : { value, label: t(`leads.chip.${value as Exclude<LeadChip, (typeof LEAD_STATUSES)[number]>}`) };
});

/** Lists that are empty for an operator by definition: what nobody has touched belongs to no operator. */
const NOBODYS: readonly LeadChip[] = ["neglected", "unrecognized"];

export default function LeadsPage() {
  const filters = useFilters(FILTER_FIELDS);
  const canSeeAll = useCan()("all:view");
  const [params, change] = usePageParams();
  const search = readSearch(params);

  const asked = patchParams(new URLSearchParams(filters.queryString), {
    ...chipParams(search.chips),
    by: search.isByWork ? "work" : null,
    q: search.text || null,
    page: String(search.page),
    page_size: String(PAGE_SIZE),
  });
  const query = useApiQuery<Schema<"LeadPage">>(`/api/leads?${asked.toString()}`);

  const isCards = search.chips.includes("unrecognized");
  const isFiltered = search.text !== "" || search.chips.length > 0 || countActive(filters, FILTER_FIELDS) > 0;
  // Only then the two readings of the period differ in a way that anybody would ask about
  const hasBasis = search.isByWork || !canSeeAll || filters.ids.operator.length > 0;

  const clear = () =>
    change({ ...Object.fromEntries(FILTER_FIELDS.map((field) => [`${field}_id`, null])), ...chipParams([]), q: null });

  return (
    <Page title={t("nav.leads")}>
      <FilterBar fields={FILTER_FIELDS} />
      <StaleBanner kinds={["telegram"]} />
      {query.data && query.data.unknown > 0 && (
        <ImportStrip>
          <StripText>
            {t("leads.unknown", { count: query.data.unknown, moment: describeMoment(query.data.as_of) })}
          </StripText>
        </ImportStrip>
      )}
      <Card flush>
        <div className="space-y-2 pb-1 pt-1 lg:space-y-3 lg:pb-2 lg:pt-3">
          <div className="flex gap-2 px-4 lg:px-5">
            <SearchInput
              label={t("leads.search")}
              defaultValue={search.text}
              delay={TYPING_PAUSE}
              onSearch={(text) => change({ q: text.trim() || null })}
              className="min-w-0 flex-1 lg:max-w-sm"
            />
            <ExcelButton
              order={{ kind: "leads_xlsx", ...filterOrder(filters, FILTER_FIELDS), ...searchOrder(search) }}
              isEmpty={query.data?.total === 0}
            />
          </div>
          <ToggleChips
            label={t("leads.chips")}
            chips={canSeeAll ? CHIPS : CHIPS.filter(({ value }) => !NOBODYS.includes(value))}
            selected={search.chips}
            onChange={(chips) => change(chipParams(chips))}
          />
        </div>
        <QueryView isFlush query={query}>
          {({ items, total, page, page_size, as_of, unknown }) =>
            total === 0 ? (
              <div className="px-4 lg:px-5">
                <NothingHere search={search} isFiltered={isFiltered} isUnknown={unknown > 0} onClear={clear} />
              </div>
            ) : (
              <>
                <div className="flex min-h-11 items-center gap-3 px-4 lg:px-5">
                  <p className="min-w-0 flex-1">
                    <span className="font-semibold">{tn(isCards ? "leads.count_cards" : "leads.count", total)}</span>
                    {search.chips.includes("neglected") && as_of && (
                      <span className="text-small text-ink-3">
                        {" "}
                        {t("leads.as_of", { moment: describeMoment(as_of) })}
                      </span>
                    )}
                  </p>
                  {hasBasis && (
                    <Select
                      plain
                      label={t("leads.by")}
                      value={search.isByWork ? "work" : "arrival"}
                      onChange={(event) => change({ by: event.target.value === "work" ? "work" : null })}
                      options={[
                        { value: "arrival", label: t("leads.by.arrival") },
                        { value: "work", label: t("leads.by.work") },
                      ]}
                    />
                  )}
                </div>
                <LeadTable
                  caption={t("nav.leads")}
                  leads={items}
                  linkTo={({ id }) => `/lidlar/${id}?${params.toString()}`}
                  isCards={isCards}
                  isNeglected={search.chips.includes("neglected")}
                  showsPhone={/\d{2}/.test(search.text)}
                />
                <Pagination
                  page={page}
                  pageSize={page_size}
                  total={total}
                  onPageChange={(next) => change({ page: String(next) })}
                />
              </>
            )
          }
        </QueryView>
      </Card>
    </Page>
  );
}

interface NothingHereProps {
  search: LeadSearch;
  isFiltered: boolean;
  /** Leads that came after the last loaded answers would be here if nobody has answered them. */
  isUnknown: boolean;
  onClear: () => void;
}

/** An empty list of neglected leads is good news, not a failed search. */
function NothingHere({ search, isFiltered, isUnknown, onClear }: NothingHereProps) {
  const canSeeAll = useCan()("all:view");
  const { data: meta } = useMeta();
  const [only] = search.chips;
  // A link from the manager: that the operator is not shown these leads does not mean that there are none
  if (!canSeeAll && NOBODYS.some((chip) => search.chips.includes(chip))) {
    return (
      <EmptyState
        icon="leads"
        title={t("leads.none.closed")}
        action={<Button onClick={onClear}>{t("filter.clear_all")}</Button>}
      />
    );
  }
  // Nobody can tell who has been waiting before the work of the operators is there
  if (search.chips.includes("neglected") && meta?.has_work === false) return <NoRows source="work" />;
  if (isUnknown) {
    return <EmptyState icon="leads" title={t("leads.none.unknown")} text={t("leads.none.unknown.text")} />;
  }
  if (search.chips.length === 1 && !search.text && (only === "neglected" || only === "unrecognized")) {
    return (
      <EmptyState
        icon="check"
        title={t(`leads.none.${only}`)}
        text={t(`leads.none.${only}.text`)}
        action={<Button onClick={onClear}>{t("filter.clear_all")}</Button>}
      />
    );
  }
  return <NoRows source="telegram" onClear={isFiltered ? onClear : undefined} />;
}
