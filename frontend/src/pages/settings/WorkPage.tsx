import { Card } from "@/components/ui/Card";
import { Select } from "@/components/ui/fields";
import { NumberField } from "@/components/ui/NumberField";
import { t, type MessageKey } from "@/i18n";
import { cx } from "@/lib/cx";
import { type SectionForm, SettingsForm } from "./SettingsForm";
import { SettingsFrame } from "./SettingsFrame";

/** Working hours of the call centre, and when a lead counts as forgotten. */
export default function WorkPage() {
  return (
    <SettingsFrame title={t("settings.page.work")}>
      <SettingsForm sections={["work", "leads"]}>
        {(form) => (
          <>
            <Card title={t("settings.work.schedule")} note={t("settings.work.schedule.text")}>
              <div className="space-y-5">
                <Weekdays form={form} />
                <div className="flex gap-4">
                  {(["start", "end"] as const).map((name) => (
                    <Select
                      key={name}
                      label={t(`settings.work.${name}`)}
                      className="w-32"
                      value={minutesOf(form.values.work[name])}
                      options={timesWith(minutesOf(form.values.work[name]))}
                      error={form.errorOf("work", name)}
                      onChange={(event) => form.set("work", { [name]: `${event.target.value}:00` })}
                    />
                  ))}
                </div>
              </div>
            </Card>
            <Card title={t("settings.work.neglect")}>
              <NumberField
                label={t("settings.work.neglect_hours")}
                hint={t("settings.work.neglect_hours.hint")}
                unit={t("settings.work.hours")}
                value={form.values.leads.neglect_hours}
                error={form.errorOf("leads", "neglect_hours")}
                onChange={(hours) => form.set("leads", { neglect_hours: hours })}
              />
            </Card>
            <Card title={t("settings.work.age")}>
              <NumberField
                label={t("settings.work.min_age")}
                hint={t("settings.work.min_age.hint")}
                unit={t("settings.work.years")}
                value={form.values.leads.min_age}
                error={form.errorOf("leads", "min_age")}
                onChange={(age) => form.set("leads", { min_age: age })}
              />
            </Card>
          </>
        )}
      </SettingsForm>
    </SettingsFrame>
  );
}

/** "09:00:00" of the API -> "09:00". */
const minutesOf = (time: string) => time.slice(0, 5);

const HALF_HOURS = Array.from(
  { length: 48 },
  (_, index) => `${String(Math.floor(index / 2)).padStart(2, "0")}:${index % 2 ? "30" : "00"}`,
);

/** Every half hour, and the stored time if it is another one. A time field would print "AM" in an English browser. */
const timesWith = (stored: string) =>
  [...new Set([...HALF_HOURS, stored])].sort().map((time) => ({ value: time, label: time }));

const WEEK = [0, 1, 2, 3, 4, 5, 6] as const;

function Weekdays({ form }: { form: SectionForm }) {
  const days = form.values.work.days ?? [];
  const error = form.errorOf("work", "days");
  return (
    <fieldset data-invalid={error ? true : undefined}>
      <legend className="mb-1.5 text-small font-medium text-ink-2">{t("settings.work.days")}</legend>
      <div className="grid max-w-md grid-cols-7 gap-1.5">
        {WEEK.map((day) => {
          const isOn = days.includes(day);
          return (
            <button
              key={day}
              type="button"
              aria-pressed={isOn}
              aria-label={t(`weekday.${day}` as MessageKey)}
              onClick={() =>
                form.set("work", { days: isOn ? days.filter((other) => other !== day) : [...days, day].sort() })
              }
              className={cx(
                "flex h-11 items-center justify-center rounded-control border font-semibold lg:h-10",
                isOn ? "border-accent bg-accent text-on-accent" : "border-rule-strong text-ink-2 hover:bg-sunken",
              )}
            >
              {t(`settings.weekday.${day}`)}
            </button>
          );
        })}
      </div>
      {error && <p className="mt-1.5 text-small text-danger">{error}</p>}
    </fieldset>
  );
}
