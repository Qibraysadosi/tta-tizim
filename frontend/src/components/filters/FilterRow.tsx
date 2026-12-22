import { useMeta } from "@/api/meta";
import { Button } from "@/components/ui/Button";
import { Icon, type IconName } from "@/components/ui/icons";
import { Popover } from "@/components/ui/Popover";
import { t, tn } from "@/i18n";
import { cx } from "@/lib/cx";
import { countActive } from "@/lib/filters";
import { formatPeriod } from "@/lib/format";
import type { FilterViewProps } from "./FilterBar";
import { OptionList } from "./OptionList";
import { PeriodFields } from "./PeriodFields";
import type { FieldInfo } from "./useFilterFields";

/** Filters of the wide layout: one row of drop-down buttons, applied at once. */
export function FilterRow({ filters, fields, periodName }: FilterViewProps) {
  const { data: meta } = useMeta();
  const hasActive = countActive(filters, fields.map(({ field }) => field)) > 0;

  return (
    <div role="group" aria-label={t("filter.title")} className="flex flex-wrap items-center gap-2">
      <Popover
        label={t("filter.period")}
        className="w-[21rem] p-3"
        trigger={(props, open) => (
          <DropButton icon="calendar" isActive isOpen={open} {...props}>
            {periodName}
            {filters.period !== "custom" && (
              <span className="ml-2 text-small font-normal text-ink-3">{formatPeriod(filters.from, filters.to)}</span>
            )}
          </DropButton>
        )}
      >
        {(close) => (
          <PeriodFields
            value={filters}
            firstDay={meta?.first_day}
            onChange={(choice) => {
              filters.update(choice);
              if (choice.period !== "custom") close();
            }}
          />
        )}
      </Popover>
      {fields.map((info) => {
        const selected = filters.ids[info.field];
        const choice = describeChoice(info, selected);
        return (
          <Popover
            key={info.field}
            label={info.label}
            trigger={(props, open) => (
              <DropButton
                isActive={selected.length > 0}
                isOpen={open}
                aria-label={choice ? `${info.label}: ${choice}` : info.label}
                {...props}
              >
                {selected.length > 1 ? `${info.label}: ${choice}` : choice || info.label}
              </DropButton>
            )}
          >
            {() => (
              <OptionList
                label={info.label}
                options={info.options}
                selected={selected}
                onChange={(ids) => filters.update({ ids: { ...filters.ids, [info.field]: ids } })}
              />
            )}
          </Popover>
        );
      })}
      {hasActive && (
        <Button variant="ghost" className="px-3" onClick={filters.clear}>
          {t("filter.clear")}
        </Button>
      )}
    </div>
  );
}

/** The name of a single choice, "3 ta" for several, an empty text for none. */
function describeChoice({ nameOf }: FieldInfo, selected: readonly number[]): string {
  const [first] = selected;
  if (first === undefined) return "";
  return selected.length === 1 ? (nameOf(first) ?? "…") : tn("filter.selected", selected.length);
}

interface DropButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  icon?: IconName;
  isActive: boolean;
  isOpen: boolean;
}

function DropButton({ icon, isActive, isOpen, children, ...rest }: DropButtonProps) {
  return (
    <button
      type="button"
      className={cx(
        "flex h-10 max-w-[18rem] items-center gap-2 rounded-control border bg-sheet px-3 hover:bg-sunken",
        isActive ? "border-rule-strong font-semibold" : "border-rule font-medium text-ink-2",
        isOpen && "border-accent",
      )}
      {...rest}
    >
      {icon && <Icon name={icon} className="size-[1.125rem] text-ink-2" />}
      <span className="truncate">{children}</span>
      <Icon name="chevron-down" className="size-3.5 text-ink-3" strokeWidth={2.25} />
    </button>
  );
}
