import { useState } from "react";
import { api } from "@/api/client";
import type { Schema } from "@/api/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { Dialog } from "@/components/ui/Dialog";
import { TextField } from "@/components/ui/fields";
import { QueryView } from "@/components/ui/states";
import { Switch } from "@/components/ui/Switch";
import { t, tn } from "@/i18n";
import { changedOf, isAbout, type Operator, OPERATORS, refusalText, useChange, useOperators } from "./api";
import { EntryForm } from "./EntryForm";
import { SettingsFrame } from "./SettingsFrame";
import { cleanUsername, isTelegramId, isUsername } from "./telegram";
import { tidy } from "./tidy";
import { NEW, useOpenedEntry } from "./useOpenedEntry";
import { WordList } from "./WordList";

const LONGEST_NAME = 120;

const COLUMNS: Column<Operator>[] = [
  { key: "name", header: t("settings.operators.name"), cell: ({ display_name: name }) => name },
  {
    key: "state",
    header: "",
    cell: ({ is_active: isActive, counts_in_reports: counts, has_account: hasAccount }) => (
      <span className="flex flex-wrap justify-end gap-1.5 lg:justify-start">
        {!isActive && <Badge>{t("settings.operators.left")}</Badge>}
        {!counts && <Badge tone="warn">{t("settings.operators.not_counted")}</Badge>}
        {hasAccount && <Badge tone="accent">{t("settings.operators.account")}</Badge>}
      </span>
    ),
    phone: "aside",
  },
  {
    key: "telegram",
    header: t("settings.operators.username"),
    cell: ({ telegram_username: username, telegram_id: id }) => (
      <span className="text-ink-2">
        {username ? `@${username}` : id === null ? t("settings.operators.no_telegram") : `ID ${id}`}
      </span>
    ),
    phone: "line",
  },
];

export default function OperatorsPage() {
  const query = useOperators();
  const opened = useOpenedEntry();
  const operator = query.data?.find(({ id }) => String(id) === opened.id) ?? null;
  return (
    <SettingsFrame title={t("settings.page.operators")} intro={t("settings.operators.intro")}>
      <Card
        title={query.data ? tn("settings.operators.total", query.data.length) : t("settings.page.operators")}
        actions={
          <Button icon="plus" onClick={() => opened.open(NEW)}>
            {t("settings.operators.add")}
          </Button>
        }
        flush
      >
        <QueryView query={query}>
          {(operators) => (
            <DataTable
              caption={t("settings.page.operators")}
              columns={COLUMNS}
              rows={operators}
              rowKey={({ id }) => id}
              rowLink={({ id }) => opened.linkTo(String(id))}
              opensDialog
            />
          )}
        </QueryView>
      </Card>
      <Dialog
        open={operator !== null || opened.id === NEW}
        onClose={opened.close}
        title={operator?.display_name ?? t("settings.operators.new")}
      >
        <OperatorForm operator={operator} onClose={opened.close} />
      </Dialog>
    </SettingsFrame>
  );
}

interface Draft {
  display_name: string;
  telegram_username: string;
  telegram_id: string;
  aliases: string[];
  counts_in_reports: boolean;
  is_active: boolean;
}

const draftOf = (operator: Operator | null): Draft => ({
  display_name: operator?.display_name ?? "",
  telegram_username: operator?.telegram_username ?? "",
  telegram_id: operator?.telegram_id?.toString() ?? "",
  aliases: operator?.aliases ?? [],
  counts_in_reports: operator?.counts_in_reports ?? true,
  is_active: operator?.is_active ?? true,
});

/** The draft as the API takes it. */
const bodyOf = (draft: Draft): Schema<"OperatorCreate"> => ({
  display_name: tidy(draft.display_name),
  telegram_username: cleanUsername(draft.telegram_username) || null,
  telegram_id: draft.telegram_id.trim() ? Number(draft.telegram_id.trim()) : null,
  aliases: draft.aliases,
  counts_in_reports: draft.counts_in_reports,
  is_active: draft.is_active,
});

function OperatorForm({ operator, onClose }: { operator: Operator | null; onClose: () => void }) {
  const [first] = useState(() => draftOf(operator));
  const [draft, setDraft] = useState(first);
  const [isChecked, setChecked] = useState(false);
  const set = (patch: Partial<Draft>) => setDraft((current) => ({ ...current, ...patch }));
  const save = useChange(
    (body: Schema<"OperatorCreate">) =>
      operator
        ? api.patch<Operator>(`${OPERATORS}/${operator.id}`, changedOf(body, bodyOf(first)))
        : api.post<Operator>(OPERATORS, body),
    { done: ({ display_name: name }) => t("settings.courses.saved", { name }) },
  );

  const name = tidy(draft.display_name);
  const username = cleanUsername(draft.telegram_username);
  const mistakes = {
    name: name ? null : t("settings.empty_person"),
    username: !username || isUsername(username) ? null : t("settings.operators.username.wrong"),
    telegramId: isTelegramId(draft.telegram_id) ? null : t("settings.operators.telegram_id.wrong"),
  };
  const isNameRefused = isAbout(save.error, name);
  const shown = (mistake: string | null) => (isChecked ? mistake : null);
  return (
    <EntryForm
      isDirty={JSON.stringify(draft) !== JSON.stringify(first)}
      isBusy={save.isPending}
      error={isNameRefused ? null : save.error}
      onClose={onClose}
      onSubmit={(done) => {
        setChecked(true);
        if (Object.values(mistakes).some(Boolean)) return;
        save.mutate(bodyOf(draft), { onSuccess: done });
      }}
    >
      <TextField
        label={t("settings.operators.name")}
        // A new one starts with its name; an existing one is opened to be looked at, without the keyboard of a phone.
        data-autofocus={operator === null || undefined}
        value={draft.display_name}
        maxLength={LONGEST_NAME}
        error={isNameRefused ? refusalText(save.error) : shown(mistakes.name)}
        onChange={(event) => set({ display_name: event.target.value })}
      />
      <TextField
        label={t("settings.operators.username")}
        value={draft.telegram_username}
        hint={t("settings.operators.username.hint")}
        error={shown(mistakes.username)}
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        onChange={(event) => set({ telegram_username: event.target.value })}
      />
      <TextField
        label={t("settings.operators.telegram_id")}
        value={draft.telegram_id}
        hint={t("settings.operators.telegram_id.hint")}
        error={shown(mistakes.telegramId)}
        inputMode="numeric"
        onChange={(event) => set({ telegram_id: event.target.value })}
      />
      <WordList
        label={t("settings.operators.words")}
        hint={t("settings.operators.words.hint")}
        words={draft.aliases}
        onChange={(aliases) => set({ aliases })}
      />
      <div className="space-y-1.5">
        <Switch
          label={t("settings.operators.counts")}
          hint={t("settings.operators.counts.hint")}
          checked={draft.counts_in_reports}
          onChange={(counts) => set({ counts_in_reports: counts })}
        />
        <Switch
          label={t("settings.operators.active")}
          hint={t(operator?.has_account ? "settings.operators.active.closes" : "settings.operators.active.hint")}
          checked={draft.is_active}
          onChange={(isActive) => set({ is_active: isActive })}
        />
      </div>
    </EntryForm>
  );
}
