import { useState } from "react";
import { api } from "@/api/client";
import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { Card } from "@/components/ui/Card";
import { TextField } from "@/components/ui/fields";
import { LeaveDialog } from "@/components/ui/LeaveDialog";
import { QueryCards } from "@/components/ui/states";
import { useLeaveGuard } from "@/hooks/useLeaveGuard";
import { t } from "@/i18n";
import { changedOf, isAbout, ORGANIZATIONS, type Organization, refusalText, useChange } from "./api";
import { SaveBar } from "./SaveBar";
import { SettingsFrame } from "./SettingsFrame";
import { tidy } from "./tidy";
import { WordList } from "./WordList";

/** Names by which citizens of the voucher list are recognised as ours. */
export default function OrganizationPage() {
  const query = useApiQuery<Organization[]>(ORGANIZATIONS);
  return (
    <SettingsFrame title={t("settings.page.organization")} intro={t("settings.organization.intro")}>
      <QueryCards query={query}>
        {(organizations) => (
          <div className="flex flex-col gap-3 lg:gap-5">
            {organizations.map((organization) => (
              <OrganizationForm key={organization.id} organization={organization} />
            ))}
          </div>
        )}
      </QueryCards>
    </SettingsFrame>
  );
}

type Draft = Pick<Organization, "name" | "short_name" | "aliases">;

const draftOf = ({ name, short_name, aliases }: Organization): Draft => ({ name, short_name, aliases });

function OrganizationForm({ organization }: { organization: Organization }) {
  const [saved, setSaved] = useState(() => draftOf(organization));
  const [draft, setDraft] = useState(saved);
  const [isChecked, setChecked] = useState(false);
  const isDirty = JSON.stringify(draft) !== JSON.stringify(saved);
  const guard = useLeaveGuard(isDirty);
  const set = (patch: Partial<Draft>) => setDraft((current) => ({ ...current, ...patch }));
  const save = useChange(
    (body: Schema<"OrganizationUpdate">) => api.patch<Organization>(`${ORGANIZATIONS}/${organization.id}`, body),
    {
      done: () => t("settings.saved"),
      onSaved: (answer) => {
        setSaved(draftOf(answer));
        setDraft(draftOf(answer));
      },
    },
  );
  const [name, shortName] = [tidy(draft.name), tidy(draft.short_name)];
  const refused = (text: string) => (isAbout(save.error, text) ? refusalText(save.error) : null);
  const missing = (text: string) => (isChecked && !text ? t("settings.empty_name") : null);
  return (
    <form
      noValidate
      className="flex flex-col gap-3 lg:gap-5"
      onSubmit={(event) => {
        event.preventDefault();
        setChecked(true);
        if (name && shortName) save.mutate(changedOf({ ...draft, name, short_name: shortName }, saved));
      }}
    >
      <Card title={saved.name}>
        <div className="space-y-5">
          <TextField
            label={t("settings.organization.name")}
            value={draft.name}
            maxLength={255}
            error={refused(name) ?? missing(name)}
            onChange={(event) => set({ name: event.target.value })}
          />
          <TextField
            label={t("settings.organization.short_name")}
            value={draft.short_name}
            maxLength={50}
            className="max-w-48"
            error={refused(shortName) ?? missing(shortName)}
            onChange={(event) => set({ short_name: event.target.value })}
          />
          <WordList
            label={t("settings.organization.words")}
            hint={t("settings.organization.words.hint")}
            words={draft.aliases}
            onChange={(aliases) => set({ aliases })}
          />
          <div className="space-y-2 rounded-control bg-sunken px-3.5 py-3 text-ink-2">
            <p>{t("settings.organization.warning")}</p>
            <p>{t("settings.organization.groups")}</p>
          </div>
        </div>
      </Card>
      {save.isError && !refused(name) && !refused(shortName) && (
        <p role="alert" className="mx-4 rounded-control bg-danger-soft px-3 py-2.5 text-danger lg:mx-0">
          {refusalText(save.error)}
        </p>
      )}
      {isDirty && (
        <SaveBar
          isBusy={save.isPending}
          onDiscard={() => {
            setDraft(saved);
            save.reset();
          }}
        />
      )}
      <LeaveDialog
        blocker={guard.blocker}
        title={t("settings.leave")}
        text={t("settings.leave.text")}
        stay={t("settings.leave.stay")}
        leave={t("settings.leave.go")}
      />
    </form>
  );
}

