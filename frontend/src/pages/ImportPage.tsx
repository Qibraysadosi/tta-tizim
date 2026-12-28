import { Link } from "react-router-dom";
import { Page } from "@/components/layout/Page";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/icons";
import { useIsWide } from "@/hooks/useMediaQuery";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { formatDateTime } from "@/lib/format";
import { type Batch, isRunning, isWaiting, questionOf, useUnfinished } from "./import/api";
import { nameOfKind } from "./import/describe";
import { History } from "./import/History";
import { SourceList } from "./import/SourceList";
import { UploadCard } from "./import/UploadCard";
import { useUpload } from "./import/useUpload";

/**
 * Files into the panel (TZ 4.8, page 11): upload, what is still waiting, how old each source is, and the history. The
 * questions about one file and its result have a page of their own, src/pages/import/BatchPage.tsx.
 */
export default function ImportPage() {
  const upload = useUpload();
  const isWide = useIsWide();
  return (
    <Page title={t("nav.import")}>
      <div className="flex flex-col gap-3 lg:grid lg:grid-cols-[3fr_2fr] lg:items-start lg:gap-5">
        <div className="flex min-w-0 flex-col gap-3 lg:gap-5">
          <UploadCard upload={upload} />
          <Unfinished />
        </div>
        <SourceList />
      </div>
      <History isWide={isWide} />
    </Page>
  );
}

/** Files that need an answer, and files that are still being read: whoever closed the page finds them again here. */
function Unfinished() {
  const files = useUnfinished().data?.items ?? [];
  return (
    <>
      <FileList title={t("import.waiting.title")} note={t("import.waiting.note")} files={files.filter(isWaiting)} />
      <FileList title={t("import.waiting.running_title")} files={files.filter(isRunning)} />
    </>
  );
}

function FileList({ title, note, files }: { title: string; note?: string; files: readonly Batch[] }) {
  if (files.length === 0) return null;
  return (
    <Card title={title} note={note} flush>
      <ul className="border-t border-rule">
        {files.map((batch) => (
          <li key={batch.id} className="border-b border-rule last:border-b-0">
            <UnfinishedFile batch={batch} />
          </li>
        ))}
      </ul>
    </Card>
  );
}

function UnfinishedFile({ batch }: { batch: Batch }) {
  const isBusy = isRunning(batch);
  const what = isBusy
    ? t("import.waiting.running")
    : questionOf(batch)
      ? t("import.waiting.question")
      : t(`import.waiting.${batch.status === "uploaded" ? "uploaded" : "needs_mapping"}`);
  return (
    <Link
      to={`/import/${batch.id}`}
      className="flex items-center gap-3 px-4 py-3 hover:bg-sunken focus-visible:-outline-offset-2 active:bg-sunken lg:px-5"
    >
      <Icon
        name={isBusy ? "retry" : "alert"}
        className={cx("size-5 self-start", isBusy ? "animate-spin text-accent" : "text-warn")}
      />
      <span className="min-w-0 flex-1">
        <span className="block font-semibold [overflow-wrap:anywhere]">{batch.file_name}</span>
        <span className="block text-small text-ink-2">{what}</span>
        <span className="block text-small text-ink-3">{`${nameOfKind(batch)}, ${formatDateTime(batch.created_at)}`}</span>
      </span>
      <span className="flex shrink-0 items-center gap-1 font-semibold text-accent">
        {t(isBusy ? "import.open" : "import.continue")}
        <Icon name="chevron-right" className="size-4" strokeWidth={2.25} />
      </span>
    </Link>
  );
}
