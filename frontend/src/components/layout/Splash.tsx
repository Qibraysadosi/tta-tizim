import { t } from "@/i18n";
import { BrandMark } from "./BrandMark";

/** The moment between opening the panel and knowing who has opened it. */
export function Splash() {
  return (
    <main role="status" className="flex min-h-viewport items-center justify-center text-accent">
      <BrandMark className="size-10 animate-pulse" />
      <span className="sr-only">{t("auth.checking")}</span>
    </main>
  );
}
