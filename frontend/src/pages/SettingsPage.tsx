import { Link } from "react-router-dom";
import { Page } from "@/components/layout/Page";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/icons";
import { useCan } from "@/hooks/useAuth";
import { t, tn } from "@/i18n";
import { useUnrecognized } from "./settings/api";
import { SETTINGS_PAGES, type SettingsGroup, type SettingsPage } from "./settings/pages";
import { RecalculationNotice } from "./settings/RecalculationNotice";

const GROUPS: readonly SettingsGroup[] = ["words", "rules", "access"];

/** Everything that can be set (TZ 4.8, page 12): a list of short pages, each about one thing. */
export default function SettingsPage() {
  const can = useCan();
  const open = SETTINGS_PAGES.filter(({ anyOf }) => can(...anyOf));
  return (
    <Page title={t("nav.settings")}>
      <RecalculationNotice />
      <div className="flex flex-col gap-3 lg:grid lg:grid-cols-3 lg:items-start lg:gap-5">
        {GROUPS.map((group) => {
          const pages = open.filter((page) => page.group === group);
          return pages.length > 0 ? <Group key={group} title={t(`settings.group.${group}`)} pages={pages} /> : null;
        })}
      </div>
    </Page>
  );
}

function Group({ title, pages }: { title: string; pages: readonly SettingsPage[] }) {
  return (
    <Card title={title} flush>
      <ul className="border-t border-rule">
        {pages.map((page) => (
          <li key={page.path} className="border-b border-rule last:border-b-0">
            <Link
              to={`/sozlamalar/${page.path}`}
              className="flex min-h-14 items-center gap-3 px-4 py-2.5 hover:bg-sunken focus-visible:-outline-offset-2 active:bg-sunken lg:px-5"
            >
              <span className="min-w-0 flex-1">
                <span className="block font-medium">{page.title}</span>
                <span className="block text-small text-ink-3">{page.text}</span>
              </span>
              {page.path === "tanilmaganlar" && <UnknownCount />}
              <Icon name="chevron-right" className="size-4 text-ink-3" />
            </Link>
          </li>
        ))}
      </ul>
    </Card>
  );
}

/** How many texts wait to be assigned: the one page of the list that has something to do on it. */
function UnknownCount() {
  const { data } = useUnrecognized(1);
  const total = data ? data.courses.total + data.districts.total + data.operators.total : 0;
  return total > 0 ? <Badge tone="warn">{tn("settings.unrecognized_count", total)}</Badge> : null;
}
