import { useState } from "react";
import { errorText } from "@/api/errors";
import type { ImportKind } from "@/api/meta";
import { Button } from "@/components/ui/Button";
import { ChoiceCards } from "@/components/ui/ChoiceCards";
import { Dialog } from "@/components/ui/Dialog";
import { t } from "@/i18n";
import { IMPORT_KINDS, useKindChoice } from "./api";

const CHOICES = IMPORT_KINDS.map((kind) => ({
  value: kind,
  label: t(`source.${kind}`),
  text: t(`import.kind.hint.${kind}`),
}));

/** "Bu qanday fayl?" Chosen first and confirmed then: a wrong kind may cost the file, and with it a new upload. */
export function KindForm({ batchId, current }: { batchId: number; current: ImportKind | null }) {
  const [kind, setKind] = useState<ImportKind | null>(current);
  const choice = useKindChoice(batchId);
  return (
    <form
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        if (kind) choice.mutate({ kind });
      }}
    >
      <ChoiceCards label={t("import.kind.title")} choices={CHOICES} value={kind} onChange={setKind} />
      {choice.isError && (
        <p role="alert" className="rounded-control bg-danger-soft px-3 py-2.5 text-danger">
          {errorText(choice.error)}
        </p>
      )}
      <Button type="submit" variant="primary" className="w-full sm:w-auto" disabled={!kind} busy={choice.isPending}>
        {t("import.kind.choose")}
      </Button>
    </form>
  );
}

/** For a file whose kind the panel guessed wrongly. */
export function KindChange({ batchId, current }: { batchId: number; current: ImportKind }) {
  const [isOpen, setOpen] = useState(false);
  return (
    <>
      <div className="flex flex-wrap items-center gap-x-2">
        <span className="text-small text-ink-2">{t("import.kind.wrong")}</span>
        <Button variant="ghost" className="-ml-2 px-2 text-small" onClick={() => setOpen(true)}>
          {t("import.kind.change")}
        </Button>
      </div>
      <Dialog open={isOpen} onClose={() => setOpen(false)} title={t("import.kind.title")}>
        <div className="px-4 py-4 sm:px-5">
          <KindForm batchId={batchId} current={current} />
        </div>
      </Dialog>
    </>
  );
}
