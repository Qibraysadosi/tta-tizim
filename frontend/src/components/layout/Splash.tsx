import { t } from "@/i18n";
import { BrandMark } from "./BrandMark";

/** The moment between opening the panel and knowing who has opened it. When it gets long, a word says that it goes on. */
export function Splash() {
  return (
    <main role="status" className="relative flex min-h-viewport items-center justify-center text-accent">
      <BrandMark className="size-10 animate-pulse" />
      <p className="absolute inset-x-0 top-1/2 animate-late pt-10 text-center text-ink-2">{t("auth.checking")}</p>
    </main>
  );
}
