import type { ReactNode } from "react";
import { cx } from "@/lib/cx";

interface CardProps {
  title?: string;
  /** One line under the title: what exactly is counted, or for which days. */
  note?: ReactNode;
  /** At the right of the title: a switch or a link. */
  actions?: ReactNode;
  /** Lets a table or list run to the edges. */
  flush?: boolean;
  className?: string;
  children: ReactNode;
}

/** A sheet of the register: on a phone it runs from edge to edge, on a computer it gets a frame. */
export function Card({ title, note, actions, flush = false, className, children }: CardProps) {
  return (
    <section
      className={cx("border-y border-rule bg-sheet lg:overflow-hidden lg:rounded-sheet lg:border", className)}
    >
      {(title ?? actions) !== undefined && (
        <header className="flex min-h-11 flex-wrap items-center gap-x-3 gap-y-2 px-4 pt-3 lg:px-5 lg:pt-4">
          <div className="min-w-0 flex-1">
            {title && <h2 className="text-lead font-semibold">{title}</h2>}
            {note && <p className="text-small text-ink-3">{note}</p>}
          </div>
          {actions}
        </header>
      )}
      <div className={flush ? "pt-2" : "px-4 pb-4 pt-3 lg:px-5 lg:pb-5"}>{children}</div>
    </section>
  );
}
