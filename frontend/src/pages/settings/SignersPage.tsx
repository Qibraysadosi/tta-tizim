import { Card } from "@/components/ui/Card";
import { TextField } from "@/components/ui/fields";
import { t } from "@/i18n";
import type { AppSettings } from "./api";
import { SettingsForm } from "./SettingsForm";
import { SettingsFrame } from "./SettingsFrame";

type Tabel = AppSettings["tabel"];

const LONGEST = 200;

/** Who signs the monthly attendance sheet (TZ 4.10), with a picture of where they will stand. */
export default function SignersPage() {
  return (
    <SettingsFrame title={t("settings.page.signers")} intro={t("settings.signers.intro")}>
      <SettingsForm sections={["tabel"]}>
        {({ values, set, errorOf }) => (
          <div className="flex flex-col gap-3 lg:grid lg:grid-cols-2 lg:items-start lg:gap-5">
            <div className="flex flex-col gap-3 lg:gap-5">
              {(["director", "responsible"] as const).map((person) => (
                <Card key={person} title={t(`settings.signers.${person}`)}>
                  <div className="space-y-4">
                    {(["title", "name"] as const).map((part) => {
                      const field = `${person}_${part}` as const;
                      return (
                        <TextField
                          key={field}
                          label={t(`settings.signers.${part}`)}
                          value={values.tabel[field]}
                          maxLength={LONGEST}
                          hint={part === "name" && !values.tabel[field].trim() ? t("settings.signers.empty") : undefined}
                          error={errorOf("tabel", field)}
                          onChange={(event) => set("tabel", { [field]: event.target.value })}
                        />
                      );
                    })}
                  </div>
                </Card>
              ))}
            </div>
            <Preview tabel={values.tabel} />
          </div>
        )}
      </SettingsForm>
    </SettingsFrame>
  );
}

/** A sketch of the sheet: the approval at the top right, the responsible person below the table. */
function Preview({ tabel }: { tabel: Tabel }) {
  const line = <span className="inline-block w-16 border-b border-ink-2 align-baseline" />;
  return (
    <Card title={t("settings.signers.preview")}>
      <div aria-hidden="true" className="mx-auto max-w-md overflow-hidden rounded-mark border border-rule-strong bg-sheet p-4 text-caption">
        <div className="ml-auto w-fit max-w-[75%] space-y-1">
          <p className="font-semibold">{t("settings.signers.approve")}</p>
          <p>{tabel.director_title}</p>
          <p>
            {line} <span className="whitespace-nowrap">{tabel.director_name}</span>
          </p>
        </div>
        <div className="my-5 grid grid-cols-8 border-l border-t border-rule">
          {Array.from({ length: 24 }, (_, index) => (
            <span key={index} className="h-4 border-b border-r border-rule" />
          ))}
        </div>
        <p>
          {tabel.responsible_title} {line} <span className="whitespace-nowrap">{tabel.responsible_name}</span>
        </p>
      </div>
    </Card>
  );
}
