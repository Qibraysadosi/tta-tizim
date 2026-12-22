import { t } from "@/i18n";
import { cx } from "@/lib/cx";

/** Grey block in the place of content that is still loading; give it the size of that content. */
export function Skeleton({ className }: { className?: string }) {
  return <span aria-hidden="true" className={cx("block animate-pulse rounded-badge bg-rule", className)} />;
}

/** Default placeholder of a list or a card, announced once to screen readers. */
export function LoadingRows({ rows = 4 }: { rows?: number }) {
  return (
    <div role="status" className="space-y-5 px-4 py-4 lg:px-5">
      <span className="sr-only">{t("action.loading")}</span>
      {Array.from({ length: rows }, (_, index) => (
        <div key={index} className="space-y-2">
          <Skeleton className="h-4 w-2/5" />
          <Skeleton className="h-3 w-3/5" />
        </div>
      ))}
    </div>
  );
}
