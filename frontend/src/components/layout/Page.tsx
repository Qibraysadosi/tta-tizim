import { type ReactNode, useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { iconButtonClass } from "@/components/ui/button-class";
import { Icon } from "@/components/ui/icons";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { ProfileMenu } from "./ProfileMenu";

interface PageProps {
  title: string;
  /** Parent page; gives a detail page its "back" button. */
  backTo?: string;
  /** Buttons at the right of the title, such as "Excel". */
  actions?: ReactNode;
  children: ReactNode;
}

/**
 * Frame of one page: the bar with its title and the column of content.
 *
 *     <Page title={t("nav.leads")} actions={…}>
 *       <FilterBar fields={["course", "source"]} />
 *       <Card title="…">…</Card>
 *     </Page>
 *
 * On a phone cards run from edge to edge and the title bar stays in view.
 */
export function Page({ title, backTo, actions, children }: PageProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  const { key } = useLocation();

  useEffect(() => {
    document.title = `${title} | ${t("app.title")}`;
  }, [title]);

  // After a click in the menu the keyboard and the screen reader continue from the new page, not from the menu.
  // "default" is the page the panel was opened with: there the browser decides. Remembered from the first render,
  // because a change of filters gives the same page a new key.
  const [isFirstPage] = useState(key === "default");
  useEffect(() => {
    if (!isFirstPage) heading.current?.focus({ preventScroll: true });
  }, [isFirstPage]);

  return (
    <>
      <header className="sticky top-0 z-20 border-b border-rule bg-sheet pt-safe-top lg:static lg:border-0 lg:bg-transparent">
        <div className="mx-auto flex h-topbar max-w-[80rem] items-center gap-1 pl-4 pr-2 lg:h-auto lg:px-8 lg:pt-7">
          {backTo && (
            <Link to={backTo} aria-label={t("nav.back")} title={t("nav.back")} className={cx(iconButtonClass, "-ml-3")}>
              <Icon name="chevron-left" className="size-6" />
            </Link>
          )}
          <h1 ref={heading} tabIndex={-1} className="min-w-0 flex-1 truncate text-title font-semibold lg:text-heading">
            {title}
          </h1>
          {actions}
          <div className="lg:hidden">
            <ProfileMenu variant="topbar" />
          </div>
        </div>
      </header>
      <main
        id="main"
        className="mx-auto flex max-w-[80rem] flex-col gap-3 pb-[calc(var(--bottomnav-height)+var(--safe-bottom)+1.5rem)] lg:gap-5 lg:px-8 lg:pb-12 lg:pt-5"
      >
        {children}
      </main>
    </>
  );
}
