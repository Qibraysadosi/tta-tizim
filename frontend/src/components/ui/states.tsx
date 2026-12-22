/** What a page shows instead of data: nothing imported yet, nothing found, or an error. */
import type { UseQueryResult } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { errorText } from "@/api/errors";
import type { ImportKind } from "@/api/meta";
import { useCan } from "@/hooks/useAuth";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { Button } from "./Button";
import { buttonClass } from "./button-class";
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

/** Nothing has been imported yet: says which file is needed, where it comes from and who can upload it. */
export function NoData({ source }: { source: ImportKind }) {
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

/** There is data, but the filters leave nothing of it. */
export function NothingFound({ onClear }: { onClear?: () => void }) {
  return (
    <EmptyState
      icon="search"
      title={t("empty.filtered.title")}
      text={t("empty.filtered.text")}
      action={onClear && <Button onClick={onClear}>{t("filter.clear_all")}</Button>}
    />
  );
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
  children: (data: Result) => ReactNode;
}

/**
 * One way for every page to go from "loading" to "error" or "data". After a change of filters the old answer stays,
 * dimmed, until the new one arrives.
 */
export function QueryView<Result>({ query, loading = <LoadingRows />, children }: QueryViewProps<Result>) {
  if (query.data !== undefined) {
    return (
      <div
        aria-busy={query.isPlaceholderData || undefined}
        className={cx("transition-opacity", query.isPlaceholderData && "opacity-50")}
      >
        {children(query.data)}
      </div>
    );
  }
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  return loading;
}
