import { Card } from "@/components/ui/Card";
import { hasMessage, t } from "@/i18n";
import type { AppSettings } from "./api";
import { STANDARD_WORDS } from "./card-words";
import { SettingsForm } from "./SettingsForm";
import { SettingsFrame } from "./SettingsFrame";
import { WordList } from "./WordList";

type Cards = AppSettings["cards"];

/** The lists of words; `layouts`, which tell the source of a lead, are changed by a programmer. */
const LISTS = [
  "name",
  "surname",
  "patronymic",
  "phone",
  "extra_contact",
  "age",
  "district",
  "course",
  "headings",
] as const satisfies readonly (keyof Cards)[];

const hintOf = (name: string): string | undefined => {
  const key = `settings.cards.${name}.hint`;
  return hasMessage(key) ? t(key) : undefined;
};

/** Words by which the parts of a lead card are found (TZ 2.1): a new bot may write "Ismingiz" instead of "Ism". */
export default function CardsPage() {
  return (
    <SettingsFrame title={t("settings.page.cards")} intro={t("settings.cards.intro")}>
      <SettingsForm sections={["cards"]}>
        {({ values, set, errorOf }) => (
          <Card title={t("settings.cards.lists")} note={`${t("settings.cards.hint")} ${t("settings.cards.reread")}`}>
            <div className="space-y-7 lg:grid lg:grid-cols-2 lg:gap-x-10 lg:gap-y-8 lg:space-y-0">
              {LISTS.map((name) => (
                <WordList
                  key={name}
                  label={t(`settings.cards.${name}`)}
                  hint={hintOf(name)}
                  placeholder={t("settings.cards.word")}
                  words={values.cards[name]}
                  standard={STANDARD_WORDS[name]}
                  error={errorOf("cards", name) ?? (values.cards[name].length === 0 ? t("settings.cards.empty") : null)}
                  onChange={(words) => set("cards", { [name]: words })}
                />
              ))}
            </div>
            <p className="mt-6 max-w-prose rounded-control bg-sunken px-3.5 py-3 text-ink-2">{t("settings.cards.after")}</p>
          </Card>
        )}
      </SettingsForm>
    </SettingsFrame>
  );
}
