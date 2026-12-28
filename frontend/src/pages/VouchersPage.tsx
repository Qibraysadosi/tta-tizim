import { useCallback, useEffect, useState } from "react";
import { NavigationType, useNavigate, useNavigationType } from "react-router-dom";
import { useApiQuery } from "@/api/query";
import { filterOrder, useCreateReport } from "@/api/reports";
import type { Schema } from "@/api/types";
import { FilterBar } from "@/components/filters/FilterBar";
import { Page } from "@/components/layout/Page";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { CounterTabs } from "@/components/ui/CounterTabs";
import { Dialog } from "@/components/ui/Dialog";
import { Pagination } from "@/components/ui/Pagination";
import { SearchInput } from "@/components/ui/SearchInput";
import { Segmented } from "@/components/ui/Segmented";
import { LoadingRows } from "@/components/ui/Skeleton";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { EmptyState, NoData, NoRows, QueryView } from "@/components/ui/states";
import { useCan } from "@/hooks/useAuth";
import { type FiltersApi, useFilters } from "@/hooks/useFilters";
import { useIsWide } from "@/hooks/useMediaQuery";
import { pageNumber, patchParams, usePageParams } from "@/hooks/usePageParams";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { countActive, FILTER_FIELDS, type FilterField } from "@/lib/filters";
import { AnswerSplit, SEVERAL_COLOUR } from "./vouchers/AnswerSplit";
import { MatchDetails } from "./vouchers/MatchDetails";
import { MatchTable } from "./vouchers/MatchTable";
import { nameOf } from "./vouchers/person";
import { RulesHelp } from "./vouchers/RulesHelp";

type Subject = Schema<"MatchSubject">;
type Answer = Schema<"MatchAnswer">;
type Counts = Schema<"MatchCounts">;

/** The sheet knows neither dates nor districts, sources or operators, so only the course can narrow it. */
const FIELDS: Record<Subject, readonly FilterField[]> = {
  leads: FILTER_FIELDS,
  sheet: ["course"],
};
const ANSWERS: readonly Answer[] = ["found", "not_found", "check"];
const PAGE_SIZE = 50;

/** Every search is a question to the server; the API takes no longer texts. */
const TYPING_PAUSE = 350;
const LONGEST_SEARCH = 100;

export default function VouchersPage() {
  const isWide = useIsWide();
  const [params, change] = usePageParams();
  const subject: Subject = params.get("subject") === "sheet" ? "sheet" : "leads";

  return (
    <Page title={t("nav.vouchers")}>
      <div className="lg:flex lg:flex-wrap lg:items-center lg:gap-3">
        <div className="px-4 pt-3 lg:p-0">
          <Segmented
            wide={!isWide}
            label={t("vouchers.subject")}
            value={subject}
            onChange={(next) => change({ subject: next === "leads" ? null : next })}
            options={(["leads", "sheet"] as const).map((value) => ({ value, label: t(`vouchers.subject.${value}`) }))}
          />
        </div>
        <FilterBar fields={FIELDS[subject]} hasPeriod={subject === "leads"} />
      </div>
      <StaleBanner kinds={[subject === "leads" ? "telegram" : "sheet", "voucher"]} />
      {/* A part of its own for each: while the sheet loads, the numbers of the leads must not stand under its name */}
      <Matches key={subject} subject={subject} />
    </Page>
  );
}

/** The figures, the table and the window with one row. */
function Matches({ subject }: { subject: Subject }) {
  const [params, change] = usePageParams();
  const filters = useFilters(FIELDS[subject]);
  const answer = ANSWERS.find((code) => code === params.get("result")) ?? null;
  const text = (params.get("q") ?? "").trim().slice(0, LONGEST_SEARCH);

  const search = patchParams(new URLSearchParams(filters.queryString), {
    subject,
    result: answer,
    q: text || null,
    page: String(pageNumber(params)),
    page_size: String(PAGE_SIZE),
  });
  const query = useApiQuery<Schema<"MatchPage">>(`/api/matching?${search.toString()}`);
  const counts = query.data?.counts;

  if (counts && counts.total > 0 && counts.found === null) {
    return (
      <Card>
        <NoData source="voucher" />
      </Card>
    );
  }
  return (
    <Card flush>
      <CounterTabs
        label={t("vouchers.answers")}
        value={answer ?? "all"}
        onChange={(next) => change({ result: next === "all" ? null : next })}
        tabs={[
          { value: "all", label: t("vouchers.all"), count: counts?.total ?? null },
          { value: "found", label: t("match.found"), count: counts?.found ?? null, mark: "success" },
          { value: "not_found", label: t("match.not_found"), count: counts?.not_found ?? null, mark: "danger" },
          { value: "check", label: t("match.check"), count: counts?.to_check ?? null, mark: "warn" },
        ]}
      />
      <div className="space-y-3 px-4 py-3 lg:px-5">
        <Reliability page={query.data} answer={answer} />
        <div className="flex gap-2">
          <SearchInput
            label={t("vouchers.search")}
            defaultValue={text}
            delay={TYPING_PAUSE}
            onSearch={(next) => change({ q: next.trim().slice(0, LONGEST_SEARCH) || null })}
            className="min-w-0 flex-1 lg:max-w-sm"
          />
          <ExcelButton filters={filters} subject={subject} answer={answer} text={text} isEmpty={query.data?.total === 0} />
        </div>
      </div>
      <QueryView isFlush query={query} loading={<LoadingRows rows={6} />}>
        {(data) => (
          <>
            {data.items.length > 0 ? (
              <MatchTable
                caption={t(`vouchers.subject.${subject}`)}
                rows={data.items}
                linkTo={({ id }) => `?${patchParams(params, { row: String(id) }).toString()}`}
              />
            ) : (
              <div className="border-t border-rule px-4 lg:px-5">
                <Nobody subject={subject} answer={answer} text={text} counts={data.counts} filters={filters} />
              </div>
            )}
            <Pagination
              page={data.page}
              pageSize={data.page_size}
              total={data.total}
              onPageChange={(page) => change({ page: String(page) })}
            />
            <OpenedRow subject={subject} {...data} isCurrent={!query.isPlaceholderData} />
          </>
        )}
      </QueryView>
    </Card>
  );
}

/** How far the word "bor" can be trusted: said at once, calmly, with the way to the explanation. */
function Reliability({ page, answer }: { page: Schema<"MatchPage"> | undefined; answer: Answer | null }) {
  const [isHelpOpen, setHelpOpen] = useState(false);
  const { found = null, not_found: notFound = null, to_check: toCheck = null, several = null } = page?.counts ?? {};
  const isKnown = found !== null && notFound !== null && toCheck !== null && several !== null;
  return (
    <div>
      {isKnown && found + notFound > 0 && (
        <AnswerSplit found={found} toCheck={toCheck} several={several} notFound={notFound} />
      )}
      <div className="flex items-start gap-3 pt-1.5">
        <p className="min-w-0 flex-1 pt-1.5 text-small text-ink-2">
          {answer === "check"
            ? t("vouchers.how_to_check")
            : isKnown && <Doubts found={found} toCheck={toCheck} several={several} />}
        </p>
        <Button variant="ghost" icon="info" className="-mr-2 shrink-0 px-2 text-small" onClick={() => setHelpOpen(true)}>
          {t("vouchers.help.short")}
        </Button>
      </div>
      {page && (
        <RulesHelp
          open={isHelpOpen}
          onClose={() => setHelpOpen(false)}
          counts={page.counts.rules}
          settings={page.rules}
        />
      )}
    </div>
  );
}

/** "130 tasini tekshirib ko'ring, yana 56 tasida bir nechta nomzod bor": nothing when every "bor" is certain. */
function Doubts({ found, toCheck, several }: { found: number; toCheck: number; several: number }) {
  if (toCheck + several === 0) return null;
  return (
    <>
      {toCheck > 0 && t("vouchers.doubtful.check", { found, count: toCheck })}
      {toCheck > 0 && several > 0 && ", "}
      {several > 0 && (
        <>
          <span className={cx("mr-1 inline-block size-2.5 rounded-[2px]", SEVERAL_COLOUR)} />
          {toCheck > 0
            ? t("vouchers.doubtful.also_several", { count: several })
            : t("vouchers.doubtful.several", { found, count: several })}
        </>
      )}
      .
    </>
  );
}

interface ExcelButtonProps {
  filters: FiltersApi;
  subject: Subject;
  answer: Answer | null;
  text: string;
  isEmpty: boolean;
}

/** The whole list as it is on the screen, not only this page of it. */
function ExcelButton({ filters, subject, answer, text, isEmpty }: ExcelButtonProps) {
  const canExport = useCan()("export");
  const report = useCreateReport();
  if (!canExport) return null;
  return (
    <Button
      icon="download"
      busy={report.isPending}
      disabled={isEmpty}
      title={t("vouchers.excel_label")}
      onClick={() =>
        report.mutate({
          kind: "matching_xlsx",
          ...filterOrder(filters, FIELDS[subject]),
          subject,
          result: answer,
          q: text,
        })
      }
    >
      {t("vouchers.excel")}
    </Button>
  );
}

interface NobodyProps extends Omit<ExcelButtonProps, "isEmpty"> {
  counts: Counts;
}

/** Why the list is empty: a name that nobody has, an answer that nobody got, or no data at all. */
function Nobody({ subject, answer, text, counts, filters }: NobodyProps) {
  if (counts.total > 0 && answer) {
    return <EmptyState icon={answer === "found" ? "search" : "check"} title={t(`vouchers.nobody.${answer}`)} />;
  }
  if (text) {
    return (
      <EmptyState
        icon="search"
        title={t("vouchers.nobody_named", { text })}
        text={t("vouchers.nobody_named.text")}
      />
    );
  }
  const isFiltered = countActive(filters, FIELDS[subject]) > 0;
  return (
    <NoRows source={subject === "leads" ? "telegram" : "sheet"} onClear={isFiltered ? filters.clear : undefined} />
  );
}

interface OpenedRowProps extends Pick<Schema<"MatchPage">, "items" | "rules"> {
  subject: Subject;
  /** False while `items` are still those of the filters before. */
  isCurrent: boolean;
}

/** The window with one row. It has an address of its own, so "back" closes it and a link opens it. */
function OpenedRow({ subject, items, rules, isCurrent }: OpenedRowProps) {
  const [params] = usePageParams();
  const navigate = useNavigate();
  const wasOpenedHere = useNavigationType() === NavigationType.Push;
  const wanted = params.get("row");
  const opened = items.find(({ id }) => String(id) === wanted);

  const forget = useCallback(() => {
    const rest = patchParams(params, { row: null });
    void navigate(`?${rest.toString()}`, { replace: true, preventScrollReset: true });
  }, [navigate, params]);

  // A row of an old link that this list does not have. Kept in the address, its window would pop up with other filters.
  const isLeftOver = isCurrent && wanted !== null && !opened;
  useEffect(() => {
    if (isLeftOver) forget();
  }, [isLeftOver, forget]);

  const close = () => {
    // The window also reports that it was closed by "back": then there is nothing left to do.
    if (wanted === null) return;
    if (wasOpenedHere) void navigate(-1);
    else forget();
  };

  return (
    <Dialog open={opened !== undefined} onClose={close} title={opened ? nameOf(opened) : ""}>
      {opened?.match && <MatchDetails subject={subject} row={opened} match={opened.match} rules={rules} />}
    </Dialog>
  );
}
