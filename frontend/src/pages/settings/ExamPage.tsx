import type { ImportKind } from "@/api/meta";
import { Card } from "@/components/ui/Card";
import { NumberField } from "@/components/ui/NumberField";
import { t } from "@/i18n";
import { SettingsForm } from "./SettingsForm";
import { SettingsFrame } from "./SettingsFrame";

const SOURCES: readonly ImportKind[] = ["telegram", "sheet", "voucher", "attendance", "ads"];

/** The hours that the exam asks for (TZ 2.4), and after how many days a source counts as out of date. */
export default function ExamPage() {
  return (
    <SettingsFrame title={t("settings.page.exam")}>
      <SettingsForm sections={["exam", "freshness"]}>
        {({ values, set, errorOf }) => (
          <>
            <Card title={t("settings.exam.title")} note={t("settings.exam.text")}>
              <div className="space-y-5">
                <NumberField
                  label={t("settings.exam.group_hours")}
                  hint={t("settings.exam.group_hours.hint")}
                  unit={t("settings.exam.hours")}
                  value={values.exam.group_hours}
                  error={errorOf("exam", "group_hours")}
                  onChange={(hours) => set("exam", { group_hours: hours })}
                />
                <NumberField
                  label={t("settings.exam.min_hours")}
                  hint={t("settings.exam.min_hours.hint")}
                  unit={t("settings.exam.hours")}
                  value={values.exam.min_attendance_hours}
                  error={errorOf("exam", "min_attendance_hours")}
                  onChange={(hours) => set("exam", { min_attendance_hours: hours })}
                />
              </div>
            </Card>
            <Card title={t("settings.exam.recent")}>
              <NumberField
                label={t("settings.exam.recent_days")}
                hint={t("settings.exam.recent_days.hint")}
                unit={t("settings.exam.days")}
                value={values.exam.recent_days}
                error={errorOf("exam", "recent_days")}
                onChange={(days) => set("exam", { recent_days: days })}
              />
            </Card>
            <Card title={t("settings.freshness.title")} note={t("settings.freshness.text")}>
              <div className="space-y-5 lg:grid lg:grid-cols-2 lg:gap-5 lg:space-y-0">
                {SOURCES.map((kind) => {
                  const name = `${kind}_days` as const;
                  return (
                    <NumberField
                      key={kind}
                      label={t(`source.${kind}`)}
                      unit={t("settings.exam.days")}
                      value={values.freshness[name]}
                      error={errorOf("freshness", name)}
                      onChange={(days) => set("freshness", { [name]: days })}
                    />
                  );
                })}
              </div>
            </Card>
          </>
        )}
      </SettingsForm>
    </SettingsFrame>
  );
}
