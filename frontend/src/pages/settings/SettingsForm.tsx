import { type ReactNode, useRef, useState } from "react";
import { api } from "@/api/client";
import { LeaveDialog } from "@/components/ui/LeaveDialog";
import { QueryCards } from "@/components/ui/states";
import { useLeaveGuard } from "@/hooks/useLeaveGuard";
import { t } from "@/i18n";
import { type AppSettings, refusalText, type SectionName, SETTINGS, useChange, useSettings } from "./api";
import { errorsByField, problemsOf } from "./problems";
import { SaveBar } from "./SaveBar";

export interface SectionForm {
  values: AppSettings;
  set: <Name extends SectionName>(section: Name, patch: Partial<AppSettings[Name]>) => void;
  errorOf: (section: SectionName, field: string) => string | null;
}

interface SettingsFormProps {
  /** Sections of the settings that the page changes; the others are only read. */
  sections: readonly SectionName[];
  children: (form: SectionForm) => ReactNode;
}

const isSame = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null;

/** Only what the user has changed is sent: another administrator may have changed the rest meanwhile. */
function changesOf(now: unknown, before: unknown): Record<string, unknown> {
  if (!isRecord(now) || !isRecord(before)) return {};
  return Object.fromEntries(Object.entries(now).filter(([name, value]) => !isSame(value, before[name])));
}

/** What is wrong with a value before it is sent, or null. */
function problemOf(section: string, value: unknown): string | null {
  // A field that holds no number: as JSON it would arrive at the server as null.
  if (typeof value === "number" && Number.isNaN(value)) return t("settings.problem.float_type");
  // Without a word this part of the card would vanish from every lead that was ever read.
  if (section === "cards" && Array.isArray(value) && value.length === 0) return t("settings.cards.empty");
  return null;
}

const problemsIn = (section: string, changes: Record<string, unknown>): Record<string, string> =>
  Object.fromEntries(
    Object.entries(changes).flatMap(([name, value]) => {
      const problem = problemOf(section, value);
      return problem ? [[`${section}.${name}`, problem]] : [];
    }),
  );

/**
 * A page of settings that are saved together. It loads them, keeps the changes, shows refused values beside their fields
 * and does not let anybody leave with unsaved changes without asking.
 */
export function SettingsForm({ sections, children }: SettingsFormProps) {
  const query = useSettings();
  return (
    <QueryCards query={query}>
      {(settings) => (
        <FormBody sections={sections} initial={settings}>
          {children}
        </FormBody>
      )}
    </QueryCards>
  );
}

function FormBody({ sections, initial, children }: SettingsFormProps & { initial: AppSettings }) {
  const form = useRef<HTMLFormElement>(null);
  const [saved, setSaved] = useState(initial);
  const [values, setValues] = useState(initial);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const changed = sections.filter((name) => !isSame(values[name], saved[name]));
  const guard = useLeaveGuard(changed.length > 0);

  const showErrors = (found: Record<string, string>) => {
    setErrors(found);
    // The first one may be far above the button that was tapped.
    requestAnimationFrame(() =>
      form.current?.querySelector("[aria-invalid=true], [data-invalid]")?.scrollIntoView({ block: "center" }),
    );
  };

  const save = useChange(
    async (names: readonly SectionName[]) => {
      let stored = saved;
      for (const name of names) {
        try {
          stored = await api.put<AppSettings>(`${SETTINGS}/${name}`, changesOf(values[name], stored[name]));
        } catch (error) {
          // What was saved before the refusal stays saved.
          setSaved(stored);
          showErrors(errorsByField(name, problemsOf(error)));
          throw error;
        }
      }
      return stored;
    },
    {
      done: () => t("settings.saved"),
      onSaved: (stored) => {
        setSaved(stored);
        setValues(stored);
      },
    },
  );

  const submit = () => {
    const wrong = Object.assign({}, ...changed.map((name) => problemsIn(name, changesOf(values[name], saved[name])))) as Record<
      string,
      string
    >;
    if (Object.keys(wrong).length > 0) {
      showErrors(wrong);
      return;
    }
    setErrors({});
    save.mutate(changed);
  };

  const set: SectionForm["set"] = (section, patch) => {
    setValues((current) => ({ ...current, [section]: { ...current[section], ...patch } }));
    const touched = Object.keys(patch).map((name) => `${section}.${name}`);
    setErrors((current) => Object.fromEntries(Object.entries(current).filter(([name]) => !touched.includes(name))));
  };

  return (
    <form
      ref={form}
      noValidate
      className="flex flex-col gap-3 lg:gap-5"
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      {children({ values, set, errorOf: (section, field) => errors[`${section}.${field}`] ?? null })}
      {save.isError && (
        <p role="alert" className="mx-4 rounded-control bg-danger-soft px-3 py-2.5 text-danger lg:mx-0">
          {refusalText(save.error)}
        </p>
      )}
      {changed.length > 0 && (
        <SaveBar
          isBusy={save.isPending}
          onDiscard={() => {
            setValues(saved);
            setErrors({});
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
