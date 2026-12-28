import { useState } from "react";
import type { Schema } from "@/api/types";
import { StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Select, TextField } from "@/components/ui/fields";
import { Icon } from "@/components/ui/icons";
import { IconButton } from "@/components/ui/IconButton";
import { t } from "@/i18n";
import { LEAD_STATUSES } from "@/lib/statuses";
import { type SectionForm, SettingsForm } from "./SettingsForm";
import { SettingsFrame } from "./SettingsFrame";

type Status = Schema<"LeadStatus">;

const STATUSES = LEAD_STATUSES.filter((status): status is Status => status !== "none");
const STATUS_OPTIONS = STATUSES.map((status) => ({ value: status, label: t(`status.${status}`) }));

/** "1️⃣" is a digit under a key cap, the only emoji with a letter or digit in it. */
const KEY_CAP = /[0-9#*]\uFE0F?\u20E3/gu;

/** Letters and digits are no reaction; the server refuses them, too. */
const isEmoji = (text: string) =>
  text.length > 0 && text.length <= 32 && !/[\p{L}\p{N}]/u.test(text.replace(KEY_CAP, ""));

/** Which reaction means which result of a call (TZ 2.2), and which one wins when a lead has several. */
export default function ReactionsPage() {
  return (
    <SettingsFrame title={t("settings.page.reactions")} intro={t("settings.reactions.intro")}>
      <SettingsForm sections={["status_map"]}>
        {(form) => (
          <>
            <Meanings form={form} />
            <Priority form={form} />
          </>
        )}
      </SettingsForm>
    </SettingsFrame>
  );
}

function Meanings({ form }: { form: SectionForm }) {
  const reactions = form.values.status_map.reactions ?? {};
  const setReactions = (next: Record<string, Status>) => form.set("status_map", { reactions: next });
  const error = form.errorOf("status_map", "reactions");
  const entries = Object.entries(reactions);
  return (
    <Card title={t("settings.reactions.table")}>
      <div data-invalid={error ? true : undefined}>
        {error && (
          <p role="alert" className="mb-3 text-small text-danger">
            {error}
          </p>
        )}
        {entries.length === 0 && <p className="mb-3 text-ink-2">{t("settings.reactions.none")}</p>}
        <ul className="space-y-2.5 lg:max-w-xl">
          {entries.map(([emoji, status]) => (
            <li key={emoji} className="flex items-center gap-2.5">
              <span className="w-10 text-center text-[1.75rem] leading-none" aria-hidden="true">
                {emoji}
              </span>
              <Select
                hideLabel
                label={t("settings.reactions.meaning", { emoji })}
                className="min-w-0 flex-1"
                value={status}
                options={STATUS_OPTIONS}
                onChange={(event) => setReactions({ ...reactions, [emoji]: event.target.value as Status })}
              />
              <IconButton
                icon="trash"
                label={t("settings.reactions.remove", { emoji })}
                onClick={() => setReactions(Object.fromEntries(entries.filter(([other]) => other !== emoji)))}
              />
            </li>
          ))}
        </ul>
        <NewReaction
          known={Object.keys(reactions)}
          onAdd={(emoji, status) => setReactions({ ...reactions, [emoji]: status })}
        />
      </div>
    </Card>
  );
}

interface NewReactionProps {
  known: readonly string[];
  onAdd: (emoji: string, status: Status) => void;
}

/** Not a form of its own: the page is one form, and a button without "submit" adds only to the list. */
function NewReaction({ known, onAdd }: NewReactionProps) {
  const [emoji, setEmoji] = useState("");
  const [status, setStatus] = useState<Status>("keladi");
  const [error, setError] = useState<string | null>(null);
  const add = () => {
    const text = emoji.trim();
    if (known.includes(text)) setError(t("settings.reactions.exists", { emoji: text }));
    else if (!isEmoji(text)) setError(t("settings.reactions.not_emoji"));
    else {
      onAdd(text, status);
      setEmoji("");
      setError(null);
    }
  };
  return (
    <div className="mt-5 grid grid-cols-[7rem_1fr] items-start gap-2.5 border-t border-rule pt-4 lg:max-w-xl lg:grid-cols-[7.5rem_1fr_auto]">
      <TextField
        label={t("settings.reactions.new")}
        value={emoji}
        className="text-center"
        autoComplete="off"
        error={error}
        onChange={(event) => {
          setEmoji(event.target.value);
          setError(null);
        }}
        onKeyDown={(event) => {
          if (event.key !== "Enter") return;
          event.preventDefault();
          add();
        }}
      />
      <Select
        label={t("settings.reactions.meaning_of_new")}
        value={status}
        options={STATUS_OPTIONS}
        onChange={(event) => setStatus(event.target.value as Status)}
      />
      <Button icon="plus" className="col-span-2 lg:col-span-1 lg:mt-6" onClick={add}>
        {t("action.add")}
      </Button>
      <p className="col-span-2 text-small text-ink-3 lg:col-span-3">{t("settings.reactions.new.hint")}</p>
    </div>
  );
}

/** Order of the results; two buttons per line, because dragging a line is hard with a thumb and impossible with keys. */
function Priority({ form }: { form: SectionForm }) {
  const order = form.values.status_map.priority ?? [];
  const error = form.errorOf("status_map", "priority");
  const move = (from: number, to: number) => {
    const next = [...order];
    const [status] = next.splice(from, 1);
    if (status) next.splice(to, 0, status);
    form.set("status_map", { priority: next });
  };
  return (
    <Card title={t("settings.reactions.priority")} note={t("settings.reactions.priority.text")}>
      {error && (
        <p role="alert" data-invalid className="mb-3 text-small text-danger">
          {error}
        </p>
      )}
      <ol className="divide-y divide-rule rounded-control border border-rule">
        {order.map((status, index) => (
          <li key={status} className="flex items-center gap-3 py-0.5 pl-3.5 pr-1">
            <span className="w-5 text-small font-semibold text-ink-3">{index + 1}</span>
            <span className="min-w-0 flex-1">
              <StatusBadge status={status} />
            </span>
            {(["up", "down"] as const).map((direction) => {
              const target = direction === "up" ? index - 1 : index + 1;
              return (
                <button
                  key={direction}
                  type="button"
                  aria-label={t(`settings.reactions.${direction}`, { name: t(`status.${status}`) })}
                  title={t(`settings.reactions.${direction}`, { name: t(`status.${status}`) })}
                  // Not `disabled`: at the end of the list the keyboard would lose its place
                  aria-disabled={target < 0 || target >= order.length}
                  onClick={() => target >= 0 && target < order.length && move(index, target)}
                  className="flex size-11 items-center justify-center rounded-control text-ink-2 hover:bg-sunken aria-disabled:cursor-default aria-disabled:bg-transparent aria-disabled:text-rule lg:size-10"
                >
                  <Icon name={direction === "up" ? "arrow-up" : "arrow-down"} />
                </button>
              );
            })}
          </li>
        ))}
      </ol>
    </Card>
  );
}
