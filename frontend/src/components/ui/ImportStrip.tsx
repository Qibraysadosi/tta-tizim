import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useCan } from "@/hooks/useAuth";
import { t } from "@/i18n";
import { Icon } from "./icons";

/** Height and paddings of the line, also for one that can be tapped. */
export const STRIP_LINE = "flex min-h-11 w-full items-center gap-2.5 px-4 text-left lg:min-h-10 lg:px-5";

/** Above the content: some of its data are old or missing. The page where they are uploaded is one tap away. */
export function ImportStrip({ children }: { children: ReactNode }) {
  const canImport = useCan()("import");
  return (
    <div className="flex items-start border-y border-rule bg-warn-soft text-small text-warn lg:rounded-sheet lg:border">
      <div className="min-w-0 flex-1">{children}</div>
      {canImport && (
        <Link
          to="/import"
          className="flex min-h-11 min-w-11 items-center px-4 font-semibold underline underline-offset-2 focus-visible:-outline-offset-2 lg:min-h-10 lg:px-5"
        >
          {t("nav.import")}
        </Link>
      )}
    </div>
  );
}

export function StripText({ children }: { children: ReactNode }) {
  return (
    <p className={STRIP_LINE}>
      <Icon name="alert" className="size-4" />
      <span className="min-w-0 py-1.5">{children}</span>
    </p>
  );
}
