import { type ReactNode, useState } from "react";
import { Card } from "@/components/ui/Card";
import { ChoiceCards } from "@/components/ui/ChoiceCards";
import { TextField } from "@/components/ui/fields";
import { Icon } from "@/components/ui/icons";
import { NumberField } from "@/components/ui/NumberField";
import { Switch } from "@/components/ui/Switch";
import { t } from "@/i18n";
import { formatDay } from "@/lib/format";
import { type SectionForm, SettingsForm } from "./SettingsForm";
import { SettingsFrame } from "./SettingsFrame";

/** The owner's rules for finding a lead in the voucher system (TZ 4.6), each with its dates and switches. */
export default function MatchingPage() {
  return (
    <SettingsFrame title={t("settings.page.matching")} intro={t("settings.matching.intro")}>
      <SettingsForm sections={["matching"]}>
        {(form) => (
          <>
            <Card title={t("settings.matching.q1")}>
              <Explanation>{t("settings.matching.q1.text")}</Explanation>
              <Thresholds form={form} />
            </Card>
            <Card title={t("settings.matching.q2")}>
              <Explanation>{t("settings.matching.q2.text")}</Explanation>
              <DateField form={form} name="added_since" />
            </Card>
            <Card title={t("settings.matching.q3")}>
              <Explanation>{t("settings.matching.q3.text")}</Explanation>
              <ThirdRule form={form} />
            </Card>
            <Card title={t("settings.matching.where")}>
              <Switch
                label={t("settings.matching.all_institutions")}
                hint={t("settings.matching.all_institutions.hint")}
                checked={form.values.matching.all_institutions}
                onChange={(all) => form.set("matching", { all_institutions: all })}
              />
            </Card>
          </>
        )}
      </SettingsForm>
    </SettingsFrame>
  );
}

const Explanation = ({ children }: { children: ReactNode }) => (
  <p className="mb-4 max-w-prose text-ink-2">{children}</p>
);

interface FieldProps {
  form: SectionForm;
}

function DateField({ form, name }: FieldProps & { name: "added_since" | "voucher_since" }) {
  return (
    <TextField
      type="date"
      required
      className="!w-44"
      // A browser in English prints 08/01/2026, which could be January: the day stands beside it in words.
      unit={formatDay(form.values.matching[name])}
      label={t(`settings.matching.${name}`)}
      hint={name === "added_since" ? t("settings.matching.added_since.hint") : undefined}
      value={form.values.matching[name]}
      error={form.errorOf("matching", name)}
      onChange={(event) => form.set("matching", { [name]: event.target.value })}
    />
  );
}

function ThirdRule({ form }: FieldProps) {
  const { q3_enabled: isOn, q3_only_incomplete: isNarrow } = form.values.matching;
  return (
    <div className="space-y-5">
      <Switch
        label={t("settings.matching.q3.enabled")}
        hint={t("settings.matching.q3.enabled.hint")}
        checked={isOn}
        onChange={(next) => form.set("matching", { q3_enabled: next })}
      />
      {isOn && (
        <>
          <DateField form={form} name="voucher_since" />
          <ChoiceCards
            showLabel
            label={t("settings.matching.q3.whom")}
            value={isNarrow ? "incomplete" : "all"}
            onChange={(answer) => form.set("matching", { q3_only_incomplete: answer === "incomplete" })}
            choices={[
              {
                value: "incomplete",
                label: t("settings.matching.q3.incomplete"),
                text: t("settings.matching.q3.incomplete.text"),
              },
              { value: "all", label: t("settings.matching.q3.all"), text: t("settings.matching.q3.all.text") },
            ]}
          />
        </>
      )}
    </div>
  );
}

/** Stored as shares (0.95), shown and typed as per cent (95). */
const toPercent = (share: number) => Math.round(share * 1000) / 10;
const toShare = (percent: number) => Math.round(percent * 10) / 1000;

/** Rarely needed, so folded away: a wrong threshold makes every answer of the page doubtful. */
function Thresholds({ form }: FieldProps) {
  const { matching } = form.values;
  const field = (name: "exact_threshold" | "check_threshold", key: "exact" | "check") => (
    <NumberField
      label={t(`settings.matching.${key}`)}
      hint={t(`settings.matching.${key}.hint`)}
      unit={t("settings.matching.percent")}
      value={toPercent(matching[name])}
      error={form.errorOf("matching", name)}
      onChange={(percent) => form.set("matching", { [name]: toShare(percent) })}
    />
  );
  const hasError = Boolean(form.errorOf("matching", "exact_threshold") ?? form.errorOf("matching", "check_threshold"));
  // Stays unfolded: the refusal goes with the first key, and the field must not go with it.
  const [wasRefused, setRefused] = useState(false);
  if (hasError && !wasRefused) setRefused(true);
  return (
    <details className="group rounded-control border border-rule" open={hasError || wasRefused ? true : undefined}>
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 px-3.5 font-medium text-accent hover:bg-sunken [&::-webkit-details-marker]:hidden">
        <span className="flex-1">{t("settings.matching.thresholds")}</span>
        <Icon name="chevron-down" className="size-4 transition-transform group-open:rotate-180" />
      </summary>
      <div className="space-y-5 border-t border-rule px-3.5 py-4">
        <p className="max-w-prose text-small text-ink-2">{t("settings.matching.thresholds.text")}</p>
        {field("exact_threshold", "exact")}
        {field("check_threshold", "check")}
      </div>
    </details>
  );
}
