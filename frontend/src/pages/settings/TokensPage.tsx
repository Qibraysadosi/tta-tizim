import { useState } from "react";
import { api } from "@/api/client";
import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { Dialog } from "@/components/ui/Dialog";
import { TextField } from "@/components/ui/fields";
import { Icon } from "@/components/ui/icons";
import { EmptyState, QueryView } from "@/components/ui/states";
import { Switch } from "@/components/ui/Switch";
import { t, tn } from "@/i18n";
import { formatDateTime } from "@/lib/format";
import { refusalText, useChange } from "./api";
import { EntryForm } from "./EntryForm";
import { SettingsFrame } from "./SettingsFrame";
import { ShownOnce } from "./ShownOnce";
import { tidy } from "./tidy";
import { NEW, useOpenedEntry } from "./useOpenedEntry";

type Token = Schema<"TokenOut">;
type Scope = Schema<"TokenScope">;

const TOKENS = "/api/tokens";
const LONGEST_NAME = 120;

/** What a bot may send with its token. The type of the API makes a new permission without a name fail here. */
const SCOPES: Record<Scope, { label: string; hint: string }> = {
  "ingest:leads": { label: t("settings.tokens.leads"), hint: t("settings.tokens.leads.hint") },
  "ingest:events": { label: t("settings.tokens.events"), hint: t("settings.tokens.events.hint") },
};
const ALL_SCOPES = Object.keys(SCOPES) as Scope[];

/** "Lid, reaksiya va izoh yuboradi", always in the same order. */
function describeScopes(scopes: readonly Scope[]): string {
  const names = ALL_SCOPES.filter((scope) => scopes.includes(scope)).map((scope) => SCOPES[scope].label);
  const [first = "", ...others] = names;
  return t("settings.tokens.sends", { what: [first, ...others.map((name) => name.toLowerCase())].join(", ") });
}

/** Keys for bots that send leads by themselves (TZ 4.9). A token is never changed: it is made, used and stopped. */
export default function TokensPage() {
  const query = useApiQuery<Token[]>(TOKENS);
  const opened = useOpenedEntry();
  const columns: Column<Token>[] = [
    {
      key: "name",
      header: t("settings.tokens.name"),
      cell: ({ name, revoked_at: stoppedAt }) => (
        <span className={stoppedAt ? "text-ink-3 [overflow-wrap:anywhere]" : "[overflow-wrap:anywhere]"}>{name}</span>
      ),
    },
    {
      key: "scopes",
      header: t("settings.tokens.scope"),
      cell: ({ scopes }) => describeScopes(scopes),
      phone: "full",
    },
    // Enough to tell which token somebody has found in a chat or in a file.
    { key: "prefix", header: t("settings.tokens.prefix"), cell: ({ prefix }) => `${prefix}…`, phone: "line" },
    {
      key: "used",
      header: t("settings.tokens.used"),
      cell: ({ last_used_at: moment }) => (
        <span className={moment ? undefined : "text-ink-3"}>
          {/* On a phone there is no header above the moment to tell what it means. */}
          {moment && <span className="lg:hidden">{t("settings.tokens.used.label")} </span>}
          {moment ? formatDateTime(moment) : t("settings.tokens.unused")}
        </span>
      ),
      phone: "line",
    },
    {
      key: "created",
      header: t("settings.tokens.created"),
      cell: ({ created_at: moment }) => formatDateTime(moment),
      phone: "hidden",
    },
    {
      key: "state",
      header: "",
      align: "end",
      cell: ({ id, name, revoked_at: stoppedAt }) => (
        <span className="mr-3 lg:mr-0">
          {stoppedAt ? (
            <Badge>{t("settings.tokens.stopped")}</Badge>
          ) : (
            <Button aria-label={t("settings.tokens.stop.one", { name })} onClick={() => opened.open(String(id))}>
              {t("settings.tokens.stop")}
            </Button>
          )}
        </span>
      ),
      phone: "actions",
    },
  ];
  const count = query.data?.length;
  return (
    <SettingsFrame title={t("settings.page.tokens")} intro={t("settings.tokens.intro")}>
      <Card
        title={
          count === undefined
            ? t("settings.page.tokens")
            : count > 0
              ? tn("settings.tokens.total", count)
              : t("settings.tokens.none")
        }
        actions={
          <Button icon="plus" onClick={() => opened.open(NEW)}>
            {t("settings.tokens.add")}
          </Button>
        }
        flush
      >
        <QueryView query={query}>
          {(tokens) =>
            tokens.length > 0 ? (
              <DataTable caption={t("settings.page.tokens")} columns={columns} rows={tokens} rowKey={({ id }) => id} />
            ) : (
              <div className="px-4 lg:px-5">
                <EmptyState icon="lock" text={t("settings.tokens.none.text")} />
              </div>
            )
          }
        </QueryView>
      </Card>
      <Dialog open={opened.id === NEW} onClose={opened.close} title={t("settings.tokens.new")}>
        <TokenWindow onClose={opened.close} />
      </Dialog>
      <StopQuestion
        token={query.data?.find(({ id, revoked_at: at }) => String(id) === opened.id && at === null) ?? null}
        onClose={opened.close}
      />
    </SettingsFrame>
  );
}

/** Stopping cannot be taken back, and the bot fails at once: the question says when the token was used last. */
function StopQuestion({ token, onClose }: { token: Token | null; onClose: () => void }) {
  const stop = useChange((id: number) => api.post<Token>(`${TOKENS}/${id}/revoke`), {
    done: ({ name }) => t("settings.tokens.stop.done", { name }),
    onSaved: onClose,
  });
  return (
    <ConfirmDialog
      open={token !== null}
      onClose={onClose}
      title={t("settings.tokens.stop.question", { name: token?.name ?? "" })}
      confirm={t("settings.tokens.stop")}
      busy={stop.isPending}
      onConfirm={() => {
        if (token) stop.mutate(token.id);
      }}
    >
      <p>{t("settings.tokens.stop.text")}</p>
      {token?.last_used_at && (
        <p className="mt-2 font-medium text-ink">
          {t("settings.tokens.used.at", { moment: formatDateTime(token.last_used_at) })}
        </p>
      )}
      {stop.isError && (
        <p role="alert" className="mt-3 text-danger">
          {refusalText(stop.error)}
        </p>
      )}
    </ConfirmDialog>
  );
}

/** The form, and after it the token, which nobody will ever see again. */
function TokenWindow({ onClose }: { onClose: () => void }) {
  const [made, setMade] = useState<Schema<"TokenCreated"> | null>(null);
  if (!made) return <NewToken onClose={onClose} onMade={setMade} />;
  return (
    <ShownOnce
      title={t("settings.tokens.once")}
      secret={{ label: t("settings.tokens.once.label"), value: made.token }}
      copy={made.token}
      note={t("settings.tokens.once.note")}
      question={t("settings.tokens.once.leave")}
      onClose={onClose}
    >
      {t("settings.tokens.once.text", { name: made.name })}
    </ShownOnce>
  );
}

interface NewTokenProps {
  onClose: () => void;
  onMade: (token: Schema<"TokenCreated">) => void;
}

function NewToken({ onClose, onMade }: NewTokenProps) {
  const [name, setName] = useState("");
  // Leads are what nearly every bot is for; the second permission is given on purpose.
  const [scopes, setScopes] = useState<readonly Scope[]>(["ingest:leads"]);
  const [isChecked, setChecked] = useState(false);
  const create = useChange((body: Schema<"TokenCreate">) => api.post<Schema<"TokenCreated">>(TOKENS, body), {
    onSaved: onMade,
  });
  const cleanName = tidy(name);
  return (
    <EntryForm
      isDirty={name !== ""}
      isBusy={create.isPending}
      error={create.error}
      submitLabel={t("settings.tokens.submit")}
      onClose={onClose}
      onSubmit={() => {
        setChecked(true);
        if (cleanName && scopes.length > 0) create.mutate({ name: cleanName, scopes: [...scopes] });
      }}
    >
      <TextField
        label={t("settings.tokens.name")}
        value={name}
        maxLength={LONGEST_NAME}
        placeholder={t("settings.tokens.name.placeholder")}
        data-autofocus
        hint={t("settings.tokens.name.hint")}
        error={isChecked && !cleanName ? t("settings.empty_name") : null}
        onChange={(event) => setName(event.target.value)}
      />
      <fieldset>
        <legend className="mb-1 text-small font-medium text-ink-2">{t("settings.tokens.scopes")}</legend>
        {ALL_SCOPES.map((scope) => (
          <Switch
            key={scope}
            {...SCOPES[scope]}
            checked={scopes.includes(scope)}
            onChange={(isOn) => setScopes(isOn ? [...scopes, scope] : scopes.filter((other) => other !== scope))}
          />
        ))}
        {isChecked && scopes.length === 0 && (
          <p role="alert" className="mt-1.5 flex gap-1.5 text-small text-danger">
            <Icon name="alert" className="mt-px size-4" />
            {t("settings.tokens.scopes.none")}
          </p>
        )}
      </fieldset>
    </EntryForm>
  );
}
