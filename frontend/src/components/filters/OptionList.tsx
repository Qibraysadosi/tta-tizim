import { useMemo, useState } from "react";
import { useMeta } from "@/api/meta";
import { LoadingRows } from "@/components/ui/Skeleton";
import { SearchInput } from "@/components/ui/SearchInput";
import { ErrorState } from "@/components/ui/states";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import type { FilterOption } from "./useFilterFields";

interface OptionListProps {
  label: string;
  options: readonly FilterOption[];
  selected: readonly number[];
  onChange: (ids: number[]) => void;
  className?: string;
}

/** With this many options a search field is quicker than scrolling. */
const SEARCH_FROM = 10;

/** People type o' and g' in every possible way, or leave the apostrophe out. */
const searchKey = (text: string) => text.toLowerCase().replace(/['`ʻʼ‘’]/g, "");

/** Consecutive options with the same `group` under one heading. */
function groupOptions(options: readonly FilterOption[]): { name: string | undefined; options: FilterOption[] }[] {
  const groups = new Map<string | undefined, FilterOption[]>();
  for (const option of options) groups.set(option.group, [...(groups.get(option.group) ?? []), option]);
  return [...groups].map(([name, items]) => ({ name, options: items }));
}

/**
 * Check boxes for one filter field: searchable when the list is long, grouped when options have groups. Until
 * /api/meta has answered there are no options, and when it does not answer the list says so.
 */
export function OptionList({ label, options, selected, onChange, className }: OptionListProps) {
  const [text, setText] = useState("");
  const meta = useMeta();
  const groups = useMemo(() => {
    const wanted = searchKey(text.trim());
    return groupOptions(options.filter(({ name, group }) => searchKey(`${name} ${group ?? ""}`).includes(wanted)));
  }, [options, text]);

  if (meta.data === undefined) {
    if (!meta.isError) return <LoadingRows rows={2} />;
    return (
      <div className={cx("px-4", className)}>
        <ErrorState error={meta.error} onRetry={() => void meta.refetch()} />
      </div>
    );
  }

  const toggle = (id: number) =>
    onChange(selected.includes(id) ? selected.filter((other) => other !== id) : [...selected, id]);

  return (
    <div className={cx("flex min-h-0 flex-col", className)}>
      {options.length >= SEARCH_FROM && (
        <SearchInput label={t("filter.search", { name: label })} onSearch={setText} className="mx-3 my-2.5" />
      )}
      <div role="group" aria-label={label} className="min-h-0 flex-1 overflow-y-auto overscroll-contain pb-2">
        {groups.map((group) => (
          <div key={group.name ?? ""} className="border-rule [&+&]:mt-1.5 [&+&]:border-t [&+&]:pt-1.5">
            {group.name && <p className="px-4 pb-0.5 pt-1.5 text-small font-semibold text-ink-3">{group.name}</p>}
            {group.options.map((option) => (
              <label
                key={option.id}
                className="flex min-h-11 cursor-pointer items-center gap-3 px-4 hover:bg-sunken lg:min-h-9"
              >
                <input
                  type="checkbox"
                  className="size-[1.125rem] shrink-0"
                  checked={selected.includes(option.id)}
                  onChange={() => toggle(option.id)}
                />
                <span className="min-w-0 flex-1">{option.name}</span>
              </label>
            ))}
          </div>
        ))}
        {groups.length === 0 && <p className="px-4 py-3 text-ink-3">{t("filter.nothing")}</p>}
      </div>
    </div>
  );
}
