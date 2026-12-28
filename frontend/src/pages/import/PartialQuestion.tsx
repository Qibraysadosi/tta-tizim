import { useState } from "react";
import { errorText } from "@/api/errors";
import { useApiQuery } from "@/api/query";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ChoiceCards } from "@/components/ui/ChoiceCards";
import { QueryCards } from "@/components/ui/states";
import { t, type MessageKey } from "@/i18n";
import { type BatchDetail, IMPORTS, type Preview, useMapping } from "./api";
import { suggestedDraft, toAnswer } from "./mapping";

interface PartialQuestionProps {
  batch: BatchDetail;
  onShowColumns: () => void;
}

/**
 * "Bu to'liq ro'yxatmi?" The columns are known, only this answer is missing: the wizard would hide the question behind
 * two steps that are answered already.
 */
export function PartialQuestion({ batch, onShowColumns }: PartialQuestionProps) {
  const query = useApiQuery<Preview>(`${IMPORTS}/${batch.id}/preview`, { staleTime: Infinity });
  return (
    <QueryCards query={query}>
      {(preview) => <Question batch={batch} preview={preview} onShowColumns={onShowColumns} />}
    </QueryCards>
  );
}

function Question({ batch, preview, onShowColumns }: PartialQuestionProps & { preview: Preview }) {
  // The careful answer first: with it nobody is lost, whatever the file was.
  const [isFull, setFull] = useState(false);
  const mapping = useMapping(batch.id);

  const params = (batch.summary.params ?? {}) as Readonly<Record<string, number>>;
  const missing = params.missing ?? 0;
  const stored = params.stored ?? 0;
  // Attendance counts the days of students, the lists count people.
  const group = preview.kind === "attendance" ? "days" : "people";
  const sentence = `import.question.looks_partial.${group}${missing >= stored ? "_none" : ""}` as MessageKey;

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        const draft = suggestedDraft(preview);
        mapping.mutate(toAnswer(preview, { ...draft, options: { ...preview.options, full_snapshot: isFull } }));
      }}
    >
      <Card>
        <h2 className="text-title font-semibold">{t("import.question.looks_partial")}</h2>
        <p className="mt-1 max-w-prose">{t(sentence, { missing, stored })}</p>
        <p className="mt-1 max-w-prose text-ink-2">{t(`import.question.why.${group}`)}</p>
        <p className="mb-4 mt-1 max-w-prose text-small text-ink-3">{t("import.question.nothing_changed")}</p>
        <ChoiceCards
          label={t("import.question.looks_partial")}
          value={isFull ? "yes" : "no"}
          onChange={(answer) => setFull(answer === "yes")}
          choices={[
            {
              value: "no",
              label: t("import.question.no"),
              text: t(`import.question.no.${group}`),
            },
            {
              value: "yes",
              label: t("import.question.yes"),
              text: t(`import.question.yes.${group}`, { missing }),
            },
          ]}
        />
        <p className="mt-3 max-w-prose text-small text-ink-3">{t("import.option.remembered")}</p>
        {mapping.isError && (
          <p role="alert" className="mt-4 rounded-control bg-danger-soft px-3 py-2.5 text-danger">
            {errorText(mapping.error)}
          </p>
        )}
        <div className="mt-4 flex flex-wrap gap-2.5">
          <Button type="submit" variant="primary" className="w-full sm:w-auto" busy={mapping.isPending}>
            {t("import.wizard.start")}
          </Button>
          <Button variant="ghost" className="w-full sm:w-auto" onClick={onShowColumns}>
            {t("import.question.columns")}
          </Button>
        </div>
      </Card>
    </form>
  );
}
