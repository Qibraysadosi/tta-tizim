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
import { changedOf, type Course, COURSES, isAbout, refusalText, useChange, useCourses } from "./api";
import { EntryForm } from "./EntryForm";
import { SettingsFrame } from "./SettingsFrame";
import { tidy } from "./tidy";
import { NEW, useOpenedEntry } from "./useOpenedEntry";
import { WordList } from "./WordList";

/** Longest name that the server takes. */
const LONGEST_NAME = 120;

const COLUMNS: Column<Course>[] = [
  { key: "name", header: t("settings.courses.name"), cell: ({ name }) => name },
  {
    key: "state",
    header: "",
    cell: ({ is_active: isActive }) => !isActive && <Badge>{t("settings.off")}</Badge>,
    phone: "aside",
  },
  {
    key: "spellings",
    header: t("settings.courses.words"),
    cell: ({ aliases }) => (
      <span className="text-ink-2">{tn("settings.courses.spellings", aliases.length + 1)}</span>
    ),
    phone: "line",
  },
];

export default function CoursesPage() {
  const query = useCourses();
  const opened = useOpenedEntry();
  const course = query.data?.find(({ id }) => String(id) === opened.id) ?? null;
  return (
    <SettingsFrame title={t("settings.page.courses")} intro={t("settings.courses.intro")}>
      <Card
        title={query.data ? tn("settings.courses.total", query.data.length) : t("settings.page.courses")}
        actions={
          <Button icon="plus" onClick={() => opened.open(NEW)}>
            {t("settings.courses.add")}
          </Button>
        }
        flush
      >
        <QueryView query={query}>
          {(courses) => (
            <DataTable
              caption={t("settings.page.courses")}
              columns={COLUMNS}
              rows={courses}
              rowKey={({ id }) => id}
              rowLink={({ id }) => opened.linkTo(String(id))}
              opensDialog
            />
          )}
        </QueryView>
      </Card>
      <Dialog
        open={course !== null || opened.id === NEW}
        onClose={opened.close}
        title={course?.name ?? t("settings.courses.new")}
      >
        <CourseForm course={course} onClose={opened.close} />
      </Dialog>
    </SettingsFrame>
  );
}

type Draft = Pick<Course, "name" | "aliases" | "is_active">;

const EMPTY: Draft = { name: "", aliases: [], is_active: true };

const draftOf = ({ name, aliases, is_active }: Draft): Draft => ({ name, aliases, is_active });

function CourseForm({ course, onClose }: { course: Course | null; onClose: () => void }) {
  // As it was when the window was opened, although the list behind it may be read again meanwhile.
  const [first] = useState(() => draftOf(course ?? EMPTY));
  const [draft, setDraft] = useState(first);
  const [isChecked, setChecked] = useState(false);
  const set = (patch: Partial<Draft>) => setDraft((current) => ({ ...current, ...patch }));
  const save = useChange(
    (body: Schema<"CourseCreate">) =>
      course ? api.patch<Course>(`${COURSES}/${course.id}`, changedOf(body, first)) : api.post<Course>(COURSES, body),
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
        if (name) save.mutate({ ...draft, name }, { onSuccess: done });
      }}
    >
      <TextField
        label={t("settings.courses.name")}
        // A new one starts with its name; an existing one is opened to be looked at, without the keyboard of a phone.
        data-autofocus={course === null || undefined}
        value={draft.name}
        maxLength={LONGEST_NAME}
        error={isNameRefused ? refusalText(save.error) : isChecked && !name ? t("settings.empty_name") : null}
        hint={course ? t("settings.courses.name.hint") : undefined}
        onChange={(event) => set({ name: event.target.value })}
      />
      <WordList
        label={t("settings.courses.words")}
        hint={t("settings.courses.words.hint")}
        words={draft.aliases}
        onChange={(aliases) => set({ aliases })}
      />
      <Switch
        label={t("settings.courses.active")}
        hint={t("settings.courses.active.hint")}
        checked={draft.is_active}
        onChange={(isActive) => set({ is_active: isActive })}
      />
    </EntryForm>
  );
}
