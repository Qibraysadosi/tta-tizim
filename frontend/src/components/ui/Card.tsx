import type { ReactNode } from "react";
import { cx } from "@/lib/cx";

interface CardProps {
  title?: string;
  /** One line under the title: what exactly is counted, or for which days. */
  note?: ReactNode;
  /**
   * At the right of the title: a switch, a button or a link. On the wide layout it is expected to be 40 px high, as
   * these are; something smaller needs a margin of its own to stand level with the title.
   */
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
      // min-w-0: a wide table inside scrolls by itself and does not stretch the grid that the card stands in
      className={cx("min-w-0 border-y border-rule bg-sheet lg:overflow-hidden lg:rounded-sheet lg:border", className)}
    >
      {(title ?? actions) !== undefined && (
        // Actions that do not fit beside the whole title move below it. On the wide layout, where cards stand side by
        // side, a title keeps its height whatever else is in the header.
        <header className="flex min-h-11 flex-wrap items-center gap-x-3 gap-y-2 px-4 pt-3 lg:items-start lg:px-5 lg:pt-2.5">
          <div className="min-w-0 flex-auto lg:pt-2">
            {title && <h2 className="text-lead font-semibold">{title}</h2>}
            {/* No width of its own: a long note must not push the actions down */}
            {note && <p className="w-0 min-w-full text-small text-ink-3">{note}</p>}
          </div>
          {actions}
        </header>
      )}
      <div className={flush ? "pt-2" : "px-4 pb-4 pt-3 lg:px-5 lg:pb-5"}>{children}</div>
    </section>
  );
}
