import { useEffect, useRef } from "react";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { formatNumber } from "@/lib/format";
import { visiblePages } from "@/lib/pagination";
import { iconButtonClass } from "./button-class";
import { IconButton } from "./IconButton";

interface PaginationProps {
  /** Counted from 1. */
  page: number;
  pageSize: number;
  /** Rows on all pages together. */
  total: number;
  onPageChange: (page: number) => void;
}

/**
 * Nothing is drawn when everything fits on one page. An address with a page after the last one (a saved link, fewer rows
 * since) leads to the last one: an empty list would say that there is nothing.
 */
export function Pagination({ page, pageSize, total, onPageChange }: PaginationProps) {
  const pages = Math.ceil(total / pageSize);
  const isBeyond = pages > 0 && page > pages;
  const change = useRef(onPageChange);
  useEffect(() => {
    change.current = onPageChange;
  }, [onPageChange]);
  // Once: until the answer for the last page is there, this one is drawn again and again
  useEffect(() => {
    if (isBeyond) change.current(pages);
  }, [isBeyond, pages]);
  if (pages <= 1) return null;

  return (
    <nav
      aria-label={t("pagination.label")}
      className="flex items-center justify-between gap-3 border-t border-rule px-4 py-2 lg:px-5"
    >
      <p className="text-small text-ink-2">
        {t("pagination.range", {
          from: (page - 1) * pageSize + 1,
          to: Math.min(page * pageSize, total),
          total,
        })}
      </p>
      <div className="-mr-2 flex items-center">
        <IconButton
          icon="chevron-left"
          label={t("pagination.previous")}
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
        />
        {visiblePages(page, pages).map((number, index) =>
          number === null ? (
            <span key={`gap-${index}`} className="hidden w-6 text-center text-ink-3 sm:block">
              …
            </span>
          ) : (
            <button
              key={number}
              type="button"
              aria-label={t("pagination.page", { page: number })}
              aria-current={number === page ? "page" : undefined}
              onClick={() => onPageChange(number)}
              className={cx(
                iconButtonClass,
                "hidden text-small font-medium sm:inline-flex",
                number === page && "bg-accent-soft font-semibold text-accent",
              )}
            >
              {formatNumber(number)}
            </button>
          ),
        )}
        <IconButton
          icon="chevron-right"
          label={t("pagination.next")}
          disabled={page >= pages}
          onClick={() => onPageChange(page + 1)}
        />
      </div>
    </nav>
  );
}
