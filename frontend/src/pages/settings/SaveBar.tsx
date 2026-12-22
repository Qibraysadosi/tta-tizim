import { Button } from "@/components/ui/Button";
import { t } from "@/i18n";

interface SaveBarProps {
  onDiscard: () => void;
  isBusy: boolean;
}

/** Appears with the first change, within reach of the thumb. It belongs into the form: its button sends it. */
export function SaveBar({ onDiscard, isBusy }: SaveBarProps) {
  return (
    <div className="sticky bottom-[calc(var(--bottomnav-height)+var(--safe-bottom))] z-10 animate-drawer-in border-y border-rule bg-raised px-4 py-3 lg:bottom-4 lg:flex lg:items-center lg:gap-4 lg:rounded-sheet lg:border lg:px-5 lg:shadow-float">
      <p className="mb-2 text-small font-medium text-ink-2 lg:mb-0 lg:flex-1">{t("settings.unsaved")}</p>
      <div className="flex gap-2.5">
        <Button className="flex-1 lg:flex-none" onClick={onDiscard} disabled={isBusy}>
          {t("settings.discard")}
        </Button>
        <Button type="submit" variant="primary" className="flex-1 lg:flex-none" busy={isBusy}>
          {t("action.save")}
        </Button>
      </div>
    </div>
  );
}
