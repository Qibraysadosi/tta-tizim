import { type ReactNode, useState } from "react";
import { Link } from "react-router-dom";
import type { Role } from "@/api/auth";
import { api } from "@/api/client";
import { useMeta } from "@/api/meta";
import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ChoiceCards } from "@/components/ui/ChoiceCards";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { Dialog } from "@/components/ui/Dialog";
import { Select, TextField } from "@/components/ui/fields";
import { QueryView } from "@/components/ui/states";
import { Switch } from "@/components/ui/Switch";
import { useAuth, useCan, useUser } from "@/hooks/useAuth";
import { t, tn } from "@/i18n";
import { formatDateTime } from "@/lib/format";
import { type Account, refusalText, useChange, USERS } from "./api";
import { EntryForm } from "./EntryForm";
import { makePassword } from "./password";
import { SettingsFrame } from "./SettingsFrame";
import { ShownOnce } from "./ShownOnce";
import { isTelegramId } from "./telegram";
import { tidy } from "./tidy";
import { NEW, useOpenedEntry } from "./useOpenedEntry";

const ROLES: readonly Role[] = ["admin", "rahbar", "operator"];

/** Accounts of the panel (TZ 4.11): who gets in, as what, and a new password when somebody has lost theirs. */
export default function UsersPage() {
  const query = useApiQuery<Account[]>(USERS);
  const opened = useOpenedEntry();
  const me = useUser();
  const account = query.data?.find(({ id }) => String(id) === opened.id) ?? null;
  const columns: Column<Account>[] = [
    {
      key: "name",
      header: t("settings.users.full_name"),
      cell: ({ id, full_name: name }) => (
        <>
          {name}
          {id === me.id && <span className="text-small font-normal text-ink-3"> {t("settings.users.you")}</span>}
        </>
      ),
    },
    {
      key: "role",
      header: t("settings.users.role"),
      cell: ({ role, is_active: isActive }) =>
        isActive ? t(`role.${role}`) : <Badge tone="danger">{t("settings.users.blocked")}</Badge>,
      phone: "aside",
    },
    { key: "login", header: t("settings.users.login"), cell: ({ login }) => login, phone: "line" },
    {
      key: "seen",
      header: "",
      cell: ({ last_login_at: moment }) => (
        <span className="text-ink-3">
          {moment ? t("settings.users.last_login", { moment: formatDateTime(moment) }) : t("settings.users.never")}
        </span>
      ),
      phone: "line",
    },
  ];
  return (
    <SettingsFrame title={t("settings.page.users")} intro={t("settings.users.intro")}>
      <Card
        title={query.data ? tn("settings.users.total", query.data.length) : t("settings.page.users")}
        actions={
          <Button icon="plus" onClick={() => opened.open(NEW)}>
            {t("settings.users.add")}
          </Button>
        }
        flush
      >
        <QueryView query={query}>
          {(accounts) => (
            <DataTable
              caption={t("settings.page.users")}
              columns={columns}
              rows={accounts}
              rowKey={({ id }) => id}
              rowLink={({ id }) => opened.linkTo(String(id))}
              opensDialog
            />
          )}
        </QueryView>
      </Card>
      <SignOutEverywhere />
      <Dialog
        open={account !== null || opened.id === NEW}
        onClose={opened.close}
        title={account?.full_name ?? t("settings.users.new")}
      >
        <AccountWindow account={account} onClose={opened.close} />
      </Dialog>
    </SettingsFrame>
  );
}

/** For a phone or computer where the panel was left open: every session of one's own account ends, this one, too. */
function SignOutEverywhere() {
  const { signOut } = useAuth();
  const leave = useChange(async () => {
    await api.post("/api/auth/logout-everywhere");
    await signOut();
  });
  return (
    <Card title={t("settings.users.everywhere")}>
      <p className="mb-3 max-w-prose text-ink-2">{t("settings.users.everywhere.text")}</p>
      {leave.isError && (
        <p role="alert" className="mb-3 text-danger">
          {refusalText(leave.error)}
        </p>
      )}
      <Button icon="sign-out" busy={leave.isPending} onClick={() => leave.mutate(undefined)}>
        {t("settings.users.everywhere.do")}
      </Button>
    </Card>
  );
}

interface AccountWindowProps {
  account: Account | null;
  onClose: () => void;
}

/** The form, and after it the password, which nobody will ever see again. */
function AccountWindow({ account, onClose }: AccountWindowProps) {
  const [secret, setSecret] = useState<{ name: string; login: string; password: string } | null>(null);
  if (secret) return <Secret {...secret} onClose={onClose} />;
  return account ? (
    <EditAccount account={account} onClose={onClose} onSecret={setSecret} />
  ) : (
    <NewAccount onClose={onClose} onSecret={setSecret} />
  );
}

interface FormProps {
  onClose: () => void;
  onSecret: (secret: { name: string; login: string; password: string }) => void;
}

interface Draft {
  full_name: string;
  login: string;
  role: Role;
  operator_id: number | null;
  telegram_id: string;
  is_active: boolean;
}

const LOGIN = /^[A-Za-z0-9._@+-]{3,64}$/;
/** Longest password that the server takes. */
const LONGEST_PASSWORD = 200;

function mistakesOf(draft: Draft) {
  return {
    full_name: draft.full_name.trim() ? null : t("settings.empty_person"),
    login: LOGIN.test(draft.login.trim()) ? null : t("settings.users.login.wrong"),
    operator_id: draft.role === "operator" && draft.operator_id === null ? t("error.operator_required") : null,
    telegram_id: isTelegramId(draft.telegram_id) ? null : t("settings.operators.telegram_id.wrong"),
  };
}

const telegramOf = (text: string) => (text.trim() ? Number(text.trim()) : null);

function NewAccount({ onClose, onSecret }: FormProps) {
  const [draft, setDraft] = useState<Draft>({
    full_name: "",
    login: "",
    role: "operator",
    operator_id: null,
    telegram_id: "",
    is_active: true,
  });
  const [password, setPassword] = useState(makePassword);
  const [isChecked, setChecked] = useState(false);
  const mistakes = mistakesOf(draft);
  const isTooLong = password.length > LONGEST_PASSWORD;
  const save = useChange((body: Schema<"UserCreate">) => api.post<Account>(USERS, body));
  return (
    <EntryForm
      isDirty={draft.full_name !== "" || draft.login !== ""}
      isBusy={save.isPending}
      error={save.error}
      onClose={onClose}
      onSubmit={() => {
        setChecked(true);
        if (isTooLong || Object.values(mistakes).some(Boolean)) return;
        const body = {
          full_name: tidy(draft.full_name),
          login: draft.login.trim().toLowerCase(),
          role: draft.role,
          password,
          operator_id: draft.role === "operator" ? draft.operator_id : null,
          telegram_id: telegramOf(draft.telegram_id),
          is_active: true,
        };
        save.mutate(body, { onSuccess: () => onSecret({ name: body.full_name, login: body.login, password }) });
      }}
    >
      <AccountFields draft={draft} onChange={setDraft} mistakes={isChecked ? mistakes : null} isNew />
      <PasswordChoice
        password={password}
        error={isTooLong ? t("settings.problem.string_too_long", { max_length: String(LONGEST_PASSWORD) }) : null}
        onChange={setPassword}
      />
    </EntryForm>
  );
}

interface PasswordChoiceProps {
  password: string;
  error: string | null;
  onChange: (password: string) => void;
}

function PasswordChoice({ password, error, onChange }: PasswordChoiceProps) {
  return (
    <div className="flex items-start gap-2">
      <div className="min-w-0 flex-1">
        <TextField
          label={t("settings.users.password")}
          hint={t("settings.users.password.hint")}
          value={password}
          error={error}
          autoCapitalize="none"
          autoComplete="off"
          autoCorrect="off"
          spellCheck={false}
          onChange={(event) => onChange(event.target.value)}
        />
      </div>
      <Button className="mt-6 min-h-12 lg:min-h-10" icon="retry" onClick={() => onChange(makePassword())}>
        {t("settings.users.password.new")}
      </Button>
    </div>
  );
}

function EditAccount({ account, onClose, onSecret }: FormProps & { account: Account }) {
  const me = useUser();
  const isMe = account.id === me.id;
  const [first] = useState<Draft>(() => ({
    full_name: account.full_name,
    login: account.login,
    role: account.role,
    operator_id: account.operator_id,
    telegram_id: account.telegram_id?.toString() ?? "",
    is_active: account.is_active,
  }));
  const [draft, setDraft] = useState(first);
  const [isChecked, setChecked] = useState(false);
  const mistakes = mistakesOf(draft);
  const isDirty = JSON.stringify(draft) !== JSON.stringify(first);
  const save = useChange((body: Schema<"UserUpdate">) => api.patch<Account>(`${USERS}/${account.id}`, body), {
    done: ({ full_name: name }) => t("settings.users.saved", { name }),
  });
  const reset = useChange((password: string) => api.patch<Account>(`${USERS}/${account.id}`, { password }));
  return (
    <>
      <EntryForm
        isDirty={isDirty}
        isBusy={save.isPending}
        error={save.error}
        onClose={onClose}
        onSubmit={(done) => {
          setChecked(true);
          if (Object.values(mistakes).some(Boolean)) return;
          save.mutate(
            {
              full_name: tidy(draft.full_name),
              login: draft.login.trim().toLowerCase(),
              telegram_id: telegramOf(draft.telegram_id),
              ...(!isMe && { role: draft.role, is_active: draft.is_active }),
              ...(draft.role === "operator" && { operator_id: draft.operator_id }),
            },
            { onSuccess: done },
          );
        }}
      >
        <AccountFields draft={draft} onChange={setDraft} mistakes={isChecked ? mistakes : null} isMe={isMe} />
        {!isMe && (
          <Switch
            label={t("settings.users.active")}
            hint={t("settings.users.active.hint")}
            checked={draft.is_active}
            onChange={(isActive) => setDraft({ ...draft, is_active: isActive })}
          />
        )}
        <Block title={t("settings.users.reset")}>
          {isMe ? (
            <p className="text-small text-ink-2">{t("settings.users.own_password")}</p>
          ) : (
            <>
              <p className="mb-3 text-small text-ink-2">
                {t(isDirty ? "settings.users.reset.save_first" : "settings.users.reset.text")}
              </p>
              {reset.isError && (
                <p role="alert" className="mb-3 text-danger">
                  {refusalText(reset.error)}
                </p>
              )}
              <Button
                icon="key"
                busy={reset.isPending}
                disabled={isDirty}
                onClick={() => {
                  const password = makePassword();
                  reset.mutate(password, {
                    onSuccess: () => onSecret({ name: account.full_name, login: account.login, password }),
                  });
                }}
              >
                {t("settings.users.reset.do")}
              </Button>
            </>
          )}
        </Block>
      </EntryForm>
    </>
  );
}

const Block = ({ title, children }: { title: string; children: ReactNode }) => (
  <section className="border-t border-rule pt-4">
    <h3 className="mb-1 font-semibold">{title}</h3>
    {children}
  </section>
);

interface AccountFieldsProps {
  draft: Draft;
  onChange: (draft: Draft) => void;
  mistakes: ReturnType<typeof mistakesOf> | null;
  isMe?: boolean;
  isNew?: boolean;
}

function AccountFields({ draft, onChange, mistakes, isMe = false, isNew = false }: AccountFieldsProps) {
  const { data: meta } = useMeta();
  const operators = (meta?.operators ?? []).filter(({ id, is_active: isActive }) => isActive || id === draft.operator_id);
  const set = (patch: Partial<Draft>) => onChange({ ...draft, ...patch });
  return (
    <>
      <TextField
        label={t("settings.users.full_name")}
        data-autofocus={isNew || undefined}
        value={draft.full_name}
        maxLength={200}
        autoComplete="off"
        error={mistakes?.full_name}
        onChange={(event) => set({ full_name: event.target.value })}
      />
      <TextField
        label={t("settings.users.login")}
        value={draft.login}
        maxLength={64}
        hint={t("settings.users.login.hint")}
        autoCapitalize="none"
        autoComplete="off"
        autoCorrect="off"
        spellCheck={false}
        error={mistakes?.login}
        onChange={(event) => set({ login: event.target.value })}
      />
      {!isMe && (
        <ChoiceCards
          showLabel
          label={t("settings.users.role")}
          value={draft.role}
          onChange={(role) => set({ role })}
          choices={ROLES.map((role) => ({
            value: role,
            label: t(`role.${role}`),
            text: t(`settings.users.role.${role}.text`),
          }))}
        />
      )}
      {draft.role === "operator" && meta && operators.length === 0 && <NoOperators />}
      {draft.role === "operator" && (
        <Select
          label={t("settings.users.operator")}
          hint={t("settings.users.operator.hint")}
          error={mistakes?.operator_id}
          value={draft.operator_id ?? ""}
          onChange={(event) => set({ operator_id: event.target.value ? Number(event.target.value) : null })}
          options={[
            { value: "", label: t("settings.users.operator.none") },
            ...operators.map(({ id, name }) => ({ value: String(id), label: name })),
          ]}
        />
      )}
      <TextField
        label={t("settings.users.telegram_id")}
        value={draft.telegram_id}
        hint={t("settings.users.telegram_id.hint")}
        inputMode="numeric"
        autoComplete="off"
        error={mistakes?.telegram_id}
        onChange={(event) => set({ telegram_id: event.target.value })}
      />
    </>
  );
}

/** An account of an operator needs the operator first, and those are found among the people of the group. */
function NoOperators() {
  const canManage = useCan()("settings:manage");
  return (
    <div className="rounded-control bg-warn-soft px-3.5 py-3">
      <p>{t("settings.users.operator.empty")}</p>
      {canManage && (
        <Link
          to="/sozlamalar/tanilmaganlar?tur=odamlar"
          className="inline-flex min-h-11 items-center font-medium text-accent underline underline-offset-2"
        >
          {t("settings.users.operator.find")}
        </Link>
      )}
    </div>
  );
}

interface SecretProps {
  name: string;
  login: string;
  password: string;
  onClose: () => void;
}

function Secret({ name, login, password, onClose }: SecretProps) {
  const [loginLabel, passwordLabel] = [t("settings.users.login"), t("settings.users.password")];
  // Ready to be sent: the address, the login and the password in one message.
  const message = [`${window.location.origin}/kirish`, `${loginLabel}: ${login}`, `${passwordLabel}: ${password}`];
  return (
    <ShownOnce
      title={t("settings.users.once")}
      above={{ label: loginLabel, value: login }}
      secret={{ label: passwordLabel, value: password }}
      copy={message.join("\n")}
      question={t("settings.users.once.leave")}
      onClose={onClose}
    >
      {t("settings.users.once.text", { name })}
    </ShownOnce>
  );
}
