import { useEffect, useRef, useState } from "react";
import { useMeta } from "@/api/meta";
import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import { Icon } from "@/components/ui/icons";
import { t, tn } from "@/i18n";
import { cx } from "@/lib/cx";
import { countActive, type FilterField, type Filters, NO_IDS } from "@/lib/filters";
import { formatPeriod } from "@/lib/format";
import type { FilterViewProps } from "./FilterBar";
import { OptionList } from "./OptionList";
import { PeriodFields } from "./PeriodFields";
import { describeChoice, type FieldInfo } from "./useFilterFields";

/** With more chosen options of a field one chip stands for all: twelve chips would be five screens of swiping. */
const MOST_CHIPS = 2;

/**
 * Filters of a phone. The page shows one line: the period and a chip for every active filter. Everything is
 * chosen in a sheet and applied together, so that the figures are loaded once and not after every tap.
 * Without a period the button in its place names the filters themselves.
 */
export function FilterSheet({ filters, fields, periodName }: FilterViewProps) {
  const [isOpen, setOpen] = useState(false);
  const active = countActive(filters, fields.map(({ field }) => field));
  const open = () => setOpen(true);
  const choose = (field: FilterField, ids: readonly number[]) => filters.update({ ids: { ...filters.ids, [field]: ids } });

  return (
    <div role="group" aria-label={t("filter.title")} className="flex items-center gap-2 pl-3.5 pt-3">
      {/* The right edge fades: more chips can be reached by swiping. The padding keeps the last one clear of it. */}
      <div className="flex min-w-0 flex-1 items-center gap-2 overflow-x-auto py-0.5 pl-0.5 pr-5 [mask-image:linear-gradient(to_right,black_calc(100%-1.25rem),transparent)] [scrollbar-width:none]">
        <button
          type="button"
          onClick={open}
          className="flex h-11 shrink-0 items-center gap-2 whitespace-nowrap rounded-control border border-rule-strong bg-sheet px-3 text-left"
        >
          <Icon name={periodName === null ? "filter" : "calendar"} className="size-[1.125rem] text-ink-2" />
          <span>
            <span className="block font-semibold leading-5">
              {periodName ?? fields.map(({ label }) => label).join(", ")}
            </span>
            {/* "7 kun" alone does not say which days; the name of a custom period is its days */}
            {periodName !== null && filters.period !== "custom" && (
              <>
                {" "}
                <span className="block text-caption leading-[0.875rem] text-ink-2">
                  {formatPeriod(filters.from, filters.to, true)}
                </span>
              </>
            )}
          </span>
        </button>
        {fields.flatMap((info) => {
          const { field, label, nameOf } = info;
          const ids = filters.ids[field];
          if (ids.length > MOST_CHIPS) {
            return [<Chip key={field} name={`${label}: ${describeChoice(info, ids)}`} onRemove={() => choose(field, [])} />];
          }
          return ids.map((id) => (
            <Chip
              key={`${field}-${id}`}
              name={nameOf(id) ?? label}
              onRemove={() => choose(field, ids.filter((other) => other !== id))}
            />
          ));
        })}
      </div>
      {periodName !== null && (
        <button
          type="button"
          onClick={open}
          aria-label={active > 0 ? tn("filter.open_count", active) : t("filter.open")}
          className="relative mr-1.5 flex size-11 shrink-0 items-center justify-center rounded-control text-ink-2 active:bg-sunken"
        >
          <Icon name="filter" className="size-6" />
          {active > 0 && (
            <span className="absolute right-0.5 top-0.5 flex h-[1.125rem] min-w-[1.125rem] items-center justify-center rounded-full bg-accent px-1 text-caption font-semibold text-on-accent">
              {active}
            </span>
          )}
        </button>
      )}
      <FilterDialog
        open={isOpen}
        onClose={() => setOpen(false)}
        filters={filters}
        fields={fields}
        hasPeriod={periodName !== null}
      />
    </div>
  );
}

function Chip({ name, onRemove }: { name: string; onRemove: () => void }) {
  return (
    <button
      type="button"
      onClick={onRemove}
      aria-label={t("filter.remove", { name })}
      className="flex h-11 max-w-[13rem] shrink-0 items-center gap-1.5 rounded-control bg-accent-soft pl-3 pr-2.5 font-medium text-accent"
    >
      <span className="truncate">{name}</span>
      <Icon name="close" className="size-4" strokeWidth={2.25} />
    </button>
  );
}

interface FilterDialogProps extends Pick<FilterViewProps, "filters" | "fields"> {
  hasPeriod: boolean;
  open: boolean;
  onClose: () => void;
}

function FilterDialog({ open, onClose, filters, fields, hasPeriod }: FilterDialogProps) {
  // What is being chosen; the page keeps its filters until "Ko'rsatish".
  const [draft, setDraft] = useState<Filters>(filters);
  const [openField, setOpenField] = useState<FilterField | null>(null);
  const [wasOpen, setWasOpen] = useState(open);
  if (open !== wasOpen) {
    setWasOpen(open);
    if (open) setDraft(filters);
    // Nothing else to choose from: no need for another tap to see the options
    setOpenField(!hasPeriod && fields.length === 1 ? (fields[0]?.field ?? null) : null);
  }
  const { data: meta } = useMeta();

  const apply = () => {
    filters.update(draft);
    onClose();
  };

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={t("filter.title")}
      footer={
        <>
          <Button className="flex-1" onClick={() => setDraft({ ...draft, ids: NO_IDS })}>
            {t("filter.clear")}
          </Button>
          <Button variant="primary" className="flex-[2]" onClick={apply}>
            {t("filter.apply")}
          </Button>
        </>
      }
    >
      {hasPeriod && (
        <section className="px-4 pb-4 pt-3.5">
          <div className="mb-2.5 flex items-baseline justify-between gap-3">
            <h3 className="font-semibold">{t("filter.period")}</h3>
            <p className="text-small text-ink-3">{formatPeriod(draft.from, draft.to)}</p>
          </div>
          <PeriodFields
            value={draft}
            firstDay={meta?.first_day}
            onChange={(choice) => setDraft({ ...draft, ...choice })}
          />
        </section>
      )}
      {fields.map((info) => (
        <FieldSection
          key={info.field}
          info={info}
          isOpen={openField === info.field}
          onToggle={() => setOpenField(openField === info.field ? null : info.field)}
          selected={draft.ids[info.field]}
          onChange={(field, ids) => setDraft({ ...draft, ids: { ...draft.ids, [field]: ids } })}
        />
      ))}
    </Dialog>
  );
}

interface FieldSectionProps {
  info: FieldInfo;
  isOpen: boolean;
  onToggle: () => void;
  selected: readonly number[];
  onChange: (field: FilterField, ids: number[]) => void;
}

/**
 * One field as a row that unfolds its options in place. Only one is open at a time, and its row moves to the top of the
 * sheet: otherwise the options would unfold below the edge, and a tap would seem to do nothing.
 */
function FieldSection({ info, isOpen, onToggle, selected, onChange }: FieldSectionProps) {
  const { field, label, options, nameOf } = info;
  const names = selected.map(nameOf);
  const summary = names.includes(null) ? describeChoice(info, selected) : names.join(", ");

  const section = useRef<HTMLElement>(null);
  useEffect(() => {
    const element = section.current;
    const sheet = element?.parentElement;
    // The rule above the row is left out: the sheet has one of its own there
    if (isOpen && element && sheet) sheet.scrollTop = element.offsetTop + element.clientTop - sheet.offsetTop;
  }, [isOpen]);

  return (
    <section ref={section} className="border-t border-rule">
      <h3>
        <button
          type="button"
          aria-expanded={isOpen}
          onClick={onToggle}
          className="flex min-h-[3.25rem] w-full items-center gap-3 px-4 text-left focus-visible:-outline-offset-2 active:bg-sunken"
        >
          <span className="font-semibold">{label}</span>
          <span className={cx("min-w-0 flex-1 truncate text-right", selected.length > 0 ? "text-accent" : "text-ink-3")}>
            {summary || t("filter.all")}
          </span>
          <Icon name="chevron-down" className={cx("size-4 text-ink-3 transition-transform", isOpen && "rotate-180")} />
        </button>
      </h3>
      {isOpen && (
        <OptionList
          label={label}
          options={options}
          selected={selected}
          onChange={(ids) => onChange(field, ids)}
          className="max-h-[19rem] border-t border-rule bg-sunken"
        />
      )}
    </section>
  );
}
