import { useDeferredValue, useMemo, useState } from "react";
import { api } from "@/api/client";
import type { Schema } from "@/api/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { Dialog } from "@/components/ui/Dialog";
import { Select, TextField } from "@/components/ui/fields";
import { Icon } from "@/components/ui/icons";
import { SearchInput } from "@/components/ui/SearchInput";
import { EmptyState, QueryView } from "@/components/ui/states";
import { Switch } from "@/components/ui/Switch";
import { t, tn } from "@/i18n";
import { changedOf, type District, DISTRICTS, isAbout, refusalText, useChange, useDistricts } from "./api";
import { EntryForm } from "./EntryForm";
import { matchesSearch } from "./search";
import { SettingsFrame } from "./SettingsFrame";
import { tidy } from "./tidy";
import { NEW, useOpenedEntry } from "./useOpenedEntry";
import { WordList } from "./WordList";

const LONGEST_NAME = 120;

const COLUMNS: Column<District>[] = [
  { key: "name", header: t("settings.districts.name"), cell: ({ name }) => name },
  {
    key: "state",
    header: "",
    cell: ({ is_active: isActive }) => !isActive && <Badge>{t("settings.off")}</Badge>,
    phone: "aside",
  },
  {
    key: "cyrillic",
    header: t("settings.districts.name_cyr"),
    cell: ({ name_cyr: name }) => (name ? <span className="text-ink-2">{name}</span> : null),
    phone: "line",
  },
  {
    key: "spellings",
    header: t("settings.courses.words"),
    cell: ({ aliases }) =>
      aliases.length > 0 ? <span className="text-ink-2">{tn("settings.courses.spellings", aliases.length)}</span> : null,
    phone: "line",
  },
];

export default function DistrictsPage() {
  const query = useDistricts();
  const opened = useOpenedEntry();
  const district = query.data?.find(({ id }) => String(id) === opened.id) ?? null;
  const [text, setText] = useState("");
  const [region, setRegion] = useState("");
  const search = useDeferredValue(text);
  const regions = useMemo(() => [...new Set(query.data?.map((row) => row.region) ?? [])], [query.data]);

  return (
    <SettingsFrame title={t("settings.page.districts")} intro={t("settings.districts.intro")}>
      <Card
        title={query.data ? tn("settings.districts.total", query.data.length) : t("settings.page.districts")}
        actions={
          <Button icon="plus" onClick={() => opened.open(NEW)}>
            {t("settings.districts.add")}
          </Button>
        }
        flush
      >
        <div className="grid gap-2.5 px-4 pb-3 pt-1 sm:grid-cols-[1fr_16rem] lg:px-5">
          <SearchInput label={t("settings.districts.search")} onSearch={setText} />
          <RegionSelect regions={regions} value={region} onChange={setRegion} />
        </div>
        <QueryView query={query}>
          {(districts) => {
            const found = districts
              .filter((row) => (!region || row.region === region) && matchesSearch(row, search))
              // Regions stand together, in the order of the first district of each.
              .sort((a, b) => regions.indexOf(a.region) - regions.indexOf(b.region));
            return found.length > 0 ? (
              <DataTable
                caption={t("settings.page.districts")}
                columns={COLUMNS}
                rows={found}
                rowKey={({ id }) => id}
                rowLink={({ id }) => opened.linkTo(String(id))}
                opensDialog
                section={{
                  keyOf: (row) => row.region,
                  heading: (row) => (
                    <span className="flex items-baseline justify-between gap-3">
                      <span className="font-semibold">{row.region}</span>
                      <span className="text-small text-ink-3">
                        {tn("settings.districts.count", found.filter((other) => other.region === row.region).length)}
                      </span>
                    </span>
                  ),
                }}
              />
            ) : (
              <div className="border-t border-rule px-4 lg:px-5">
                <EmptyState
                  icon="search"
                  title={t("settings.districts.none", { text: search.trim() })}
                  text={t("settings.districts.none.text")}
                />
              </div>
            );
          }}
        </QueryView>
      </Card>
      <Dialog
        open={district !== null || opened.id === NEW}
        onClose={opened.close}
        title={district?.name ?? t("settings.districts.new")}
      >
        <DistrictForm district={district} regions={regions} firstRegion={region} onClose={opened.close} />
      </Dialog>
    </SettingsFrame>
  );
}

interface RegionSelectProps {
  regions: readonly string[];
  value: string;
  onChange: (region: string) => void;
}

/** Beside the search, so without a visible label: the first option says what it is. */
function RegionSelect({ regions, value, onChange }: RegionSelectProps) {
  return (
    <div className="relative">
      <select
        aria-label={t("settings.districts.region")}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="h-11 w-full appearance-none truncate rounded-control border border-rule-strong bg-sheet px-3 pr-10 text-[1rem] lg:h-10 lg:text-body"
      >
        <option value="">{t("settings.districts.all")}</option>
        {regions.map((region) => (
          <option key={region} value={region}>
            {region}
          </option>
        ))}
      </select>
      <Icon
        name="chevron-down"
        className="pointer-events-none absolute right-3 top-1/2 size-4 -translate-y-1/2 text-ink-3"
      />
    </div>
  );
}

interface DistrictFormProps {
  district: District | null;
  regions: readonly string[];
  /** The region chosen above the list: a new district most likely belongs there. */
  firstRegion: string;
  onClose: () => void;
}

type Draft = Pick<District, "name" | "name_cyr" | "region" | "aliases" | "is_active">;

const draftOf = ({ name, name_cyr, region, aliases, is_active }: Draft): Draft => ({
  name,
  name_cyr,
  region,
  aliases,
  is_active,
});

function DistrictForm({ district, regions, firstRegion, onClose }: DistrictFormProps) {
  // As it was when the window was opened, although the list behind it may be read again meanwhile.
  const [first] = useState(() =>
    draftOf(
      district ?? { name: "", name_cyr: "", region: firstRegion || (regions[0] ?? ""), aliases: [], is_active: true },
    ),
  );
  const [draft, setDraft] = useState(first);
  const [isChecked, setChecked] = useState(false);
  const set = (patch: Partial<Draft>) => setDraft((current) => ({ ...current, ...patch }));
  const save = useChange(
    (body: Schema<"DistrictCreate">) =>
      district
        ? api.patch<District>(`${DISTRICTS}/${district.id}`, changedOf(body, first))
        : api.post<District>(DISTRICTS, body),
    { done: ({ name }) => t("settings.courses.saved", { name }) },
  );
  const name = tidy(draft.name);
  const isNameRefused = isAbout(save.error, name);
  return (
    <EntryForm
      isDirty={JSON.stringify(draft) !== JSON.stringify(first)}
      isBusy={save.isPending}
      error={isNameRefused ? null : save.error}
      onClose={onClose}
      onSubmit={(done) => {
        setChecked(true);
        if (name) save.mutate({ ...draft, name, name_cyr: tidy(draft.name_cyr) }, { onSuccess: done });
      }}
    >
      {district?.is_generic ? (
        <p className="rounded-control bg-sunken px-3.5 py-3 text-ink-2">{t("settings.districts.generic")}</p>
      ) : (
        <>
          <TextField
            label={t("settings.districts.name")}
            // A new one starts with its name; an existing one is opened to be looked at, without the keyboard of a phone.
            data-autofocus={district === null || undefined}
            value={draft.name}
            maxLength={LONGEST_NAME}
            error={isNameRefused ? refusalText(save.error) : isChecked && !name ? t("settings.empty_name") : null}
            onChange={(event) => set({ name: event.target.value })}
          />
          <TextField
            label={t("settings.districts.name_cyr")}
            value={draft.name_cyr}
            maxLength={LONGEST_NAME}
            onChange={(event) => set({ name_cyr: event.target.value })}
          />
          <Select
            label={t("settings.districts.region")}
            value={draft.region}
            options={regions.map((region) => ({ value: region, label: region }))}
            onChange={(event) => set({ region: event.target.value })}
          />
        </>
      )}
      <WordList
        label={t("settings.courses.words")}
        hint={t("settings.courses.words.hint")}
        words={draft.aliases}
        onChange={(aliases) => set({ aliases })}
      />
      <Switch
        label={t("settings.districts.active")}
        hint={t("settings.districts.active.hint")}
        checked={draft.is_active}
        onChange={(isActive) => set({ is_active: isActive })}
      />
    </EntryForm>
  );
}
