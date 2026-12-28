/** What a page shows instead of data: nothing imported yet, nothing found, or an error. */
import type { UseQueryResult } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { errorText } from "@/api/errors";
import { type ImportKind, type Meta, useMeta } from "@/api/meta";
import { useCan } from "@/hooks/useAuth";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { formatDateTime } from "@/lib/format";
import { Button } from "./Button";
import { buttonClass } from "./button-class";
import { Card } from "./Card";
import { Icon, type IconName } from "./icons";
import { LoadingRows } from "./Skeleton";

interface MessageProps {
  icon: IconName;
  /** Left out when the heading of the page already says it. */
  title?: string;
  text?: ReactNode;
  action?: ReactNode;
  role?: "alert";
}

/** A message in the place of content, for a `<Card>` or a `<FullScreen>`: both bring the padding. */
export function EmptyState({ icon, title, text, action, role }: MessageProps) {
  return (
    <div role={role} className="flex max-w-lg flex-col items-start gap-3 py-5 lg:py-8">
      <Icon name={icon} className="size-8 text-ink-3" strokeWidth={1.5} />
      <div className="space-y-1">
        {title && <h2 className="text-lead font-semibold">{title}</h2>}
        {text && <p className="text-ink-2">{text}</p>}
      </div>
      {action}
    </div>
  );
}

/** What can be missing: a kind of file, or the work of the operators, which has a Telegram file of its own. */
type Source = ImportKind | "work";

/** Nothing has been imported yet: says which file is needed, where it comes from and who can upload it. */
export function NoData({ source }: { source: Source }) {
  const canImport = useCan()("import");
  return (
    <EmptyState
      icon="import"
      title={t(`empty.${source}.title`)}
      text={canImport ? t(`empty.${source}.text`) : t("empty.ask_admin")}
      action={
        canImport && (
          <Link to="/import" className={buttonClass("primary")}>
            {t("empty.open_import")}
          </Link>
        )
      }
    />
  );
}

interface NothingFoundProps {
  onClear?: () => void;
  /** False for a list without dates: a longer period would not help. */
  hasPeriod?: boolean;
}

/** There is data, but the filters leave nothing of it. */
export function NothingFound({ onClear, hasPeriod = true }: NothingFoundProps) {
  return (
    <EmptyState
      icon="search"
      title={t("empty.filtered.title")}
      text={t(hasPeriod ? "empty.filtered.text" : "empty.filtered.text_no_period")}
      action={onClear && <Button onClick={onClear}>{t("filter.clear_all")}</Button>}
    />
  );
}

/** Sources whose lists have no choice of a period. */
const UNDATED: readonly Source[] = ["sheet", "attendance"];

/** Which file has to come first before a page about `source` can show anything; null when it is there. */
function missingSource(source: Source, meta: Meta): Source | null {
  if (source === "telegram" || source === "work") {
    // Leads and work may also come without a file, through the API.
    if (meta.first_day === null) return "telegram";
    return source === "work" && !meta.has_work ? "work" : null;
  }
  return meta.freshness.some(({ kind, last_import_at }) => kind === source && last_import_at === null) ? source : null;
}

/** An empty list: `source` was never imported, or it was and the filters leave nothing of it. */
export function NoRows({ source, onClear }: { source: Source; onClear?: () => void }) {
  const { data: meta } = useMeta();
  const missing = meta ? missingSource(source, meta) : null;
  if (missing) return <NoData source={missing} />;
  return <NothingFound onClear={onClear} hasPeriod={!UNDATED.includes(source)} />;
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <EmptyState
      role="alert"
      icon="alert"
      title={t("error.title")}
      text={errorText(error)}
      action={
        onRetry && (
          <Button icon="retry" onClick={onRetry}>
            {t("action.retry")}
          </Button>
        )
      }
    />
  );
}

interface QueryViewProps<Result> {
  query: UseQueryResult<Result>;
  /** Shown during the first load only; give it the shape of the content. */
  loading?: ReactNode;
  /** Set it inside a `<Card flush>`, which leaves the padding to its content: an error then brings its own. */
  isFlush?: boolean;
  children: (data: Result) => ReactNode;
}

/** The server did not confirm what is on the screen: figures of an hour ago must not pass for those of now. */
function NotRefreshed({ dataUpdatedAt, isFetching, refetch }: UseQueryResult) {
  return (
    <div role="status" className="mb-3 flex items-center gap-2.5 bg-warn-soft px-4 text-small text-warn lg:rounded-control">
      <Icon name={isFetching ? "retry" : "alert"} className={cx("size-4", isFetching && "animate-spin")} />
      <p className="min-w-0 flex-1 py-1.5">
        {t("error.not_refreshed", { time: formatDateTime(new Date(dataUpdatedAt).toISOString()) })}
      </p>
      <button
        type="button"
        onClick={() => void refetch()}
        className="min-h-11 font-semibold underline underline-offset-2 lg:min-h-9"
      >
        {t("action.retry")}
      </button>
    </div>
  );
}

/**
 * One way for every page to go from "loading" to "error" or "data". After a change of filters the old answer stays,
 * dimmed and out of reach (nobody means to open a row that is about to go), until the new one arrives; when a later
 * refresh fails, it stays with a note about its age.
 */
export function QueryView<Result>({ query, loading = <LoadingRows />, isFlush, children }: QueryViewProps<Result>) {
  if (query.data !== undefined) {
    return (
      <div
        aria-busy={query.isPlaceholderData || undefined}
        className={cx("min-w-0 transition-opacity", query.isPlaceholderData && "pointer-events-none opacity-50")}
      >
        {query.isError && <NotRefreshed {...query} />}
        {children(query.data)}
      </div>
    );
  }
  if (query.isError) {
    const error = <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
    return isFlush ? <div className="px-4 lg:px-5">{error}</div> : error;
  }
  return loading;
}

/**
 * For "nothing here" inside a `QueryCards` while other filters load (`query.isPlaceholderData`): that answer is about the
 * filters before, and nobody knows yet whether it is still true.
 */
export function LoadingCard() {
  return (
    <Card flush>
      <LoadingRows />
    </Card>
  );
}

/** `QueryView` for content that brings its own cards: until there is content, the waiting and the error get one. */
export function QueryCards<Result>(props: QueryViewProps<Result>) {
  const { data, isError } = props.query;
  const view = <QueryView {...props} />;
  return data === undefined ? <Card flush={!isError}>{view}</Card> : view;
}
