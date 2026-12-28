import type { ReactNode } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { ApiError, errorText } from "@/api/errors";
import { Page } from "@/components/layout/Page";
import { Button } from "@/components/ui/Button";
import { buttonClass } from "@/components/ui/button-class";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/icons";
import { Notice } from "@/components/ui/Notice";
import { EmptyState, QueryCards } from "@/components/ui/states";
import { t, tn } from "@/i18n";
import { formatDateTime, formatFileSize } from "@/lib/format";
import { type BatchDetail, isTable, questionOf, useBatch } from "./api";
import { fileOf } from "./chosen-file";
import { nameOfKind } from "./describe";
import { readAs } from "./facts";
import { KindForm } from "./KindChoice";
import { PartialQuestion } from "./PartialQuestion";
import { Problems, Result } from "./Result";
import { FileButton, UploadCard } from "./UploadCard";
import { useDroppedFiles } from "./useDroppedFiles";
import { type UploadOptions, type Uploading, useUpload } from "./useUpload";
import { Wizard } from "./Wizard";

/** One file from its questions to its result (TZ 4.8, page 11). The address stays, so a reload finds it again. */
export default function BatchPage() {
  const { id = "" } = useParams();
  // Another file starts afresh, with an upload of its own.
  return <BatchView key={id} id={id} />;
}

function BatchView({ id }: { id: string }) {
  const query = useBatch(id);
  const upload = useUpload();
  // A file dropped here is the next one: the page is about a finished file most of the time.
  useDroppedFiles(([file]) => {
    if (file) void upload.start(file);
  });
  const isMissing = !/^\d+$/.test(id) || (query.error instanceof ApiError && query.error.status === 404);
  return (
    <Page title={query.data?.file_name ?? t("nav.import")} backTo="/import">
      {upload.state.status !== "idle" ? (
        <UploadCard upload={upload} />
      ) : isMissing ? (
        <Card>
          <EmptyState
            icon="search"
            title={t("import.missing")}
            text={t("import.missing.text")}
            action={
              <Link to="/import" className={buttonClass("primary")}>
                {t("nav.import")}
              </Link>
            }
          />
        </Card>
      ) : (
        <QueryCards query={query}>{(batch) => <BatchContent batch={batch} upload={upload} />}</QueryCards>
      )}
    </Page>
  );
}

interface ContentProps {
  batch: BatchDetail;
  upload: Uploading;
}

const Stack = ({ children }: { children: ReactNode }) => <div className="flex flex-col gap-3 lg:gap-5">{children}</div>;

function BatchContent({ batch, upload }: ContentProps) {
  return (
    <Stack>
      <FileFacts batch={batch} />
      <Content batch={batch} upload={upload} />
    </Stack>
  );
}

function FileFacts({ batch }: { batch: BatchDetail }) {
  const { file_size: size, created_at: moment, uploaded_by: user } = batch;
  return (
    <div className="flex flex-wrap gap-x-4 px-4 pt-1 text-small lg:px-0 lg:pt-0">
      <span className="font-medium text-ink-2">
        {nameOfKind(batch)}
        {size > 0 && `, ${formatFileSize(size)}`}
      </span>
      <span className="text-ink-3">{`${formatDateTime(moment)}, ${user?.full_name ?? t("import.by_server")}`}</span>
    </div>
  );
}

function Content({ batch, upload }: ContentProps) {
  const [params, setParams] = useSearchParams();
  const { kind, status } = batch;
  if (status === "failed") return <Failed batch={batch} upload={upload} />;
  if (status === "uploaded" || kind === null) {
    return (
      <Card title={t("import.kind.title")} note={t("import.kind.text")}>
        <KindForm batchId={batch.id} current={kind} />
      </Card>
    );
  }
  if (status === "needs_mapping") {
    if (questionOf(batch) === "looks_partial" && !params.has("columns")) {
      // `state`: the wizard counts how far it is from this page
      return <PartialQuestion batch={batch} onShowColumns={() => setParams({ columns: "1" }, { state: { depth: 1 } })} />;
    }
    return <Wizard batch={batch} />;
  }
  if (status === "running") return <Running batch={batch} />;
  return (
    <>
      {params.has("duplicate") && <Duplicate batch={batch} upload={upload} />}
      <Result batch={batch} kind={kind} />
      <Next batch={batch} upload={upload} />
    </>
  );
}

function Running({ batch }: { batch: BatchDetail }) {
  const isQueued = batch.started_at === null;
  return (
    <Card>
      <div role="status" className="flex items-start gap-3 py-1">
        <Icon name="retry" className="mt-0.5 size-6 animate-spin text-accent" />
        <div className="min-w-0 space-y-1">
          <h2 className="text-title font-semibold">{t(isQueued ? "import.queued" : "import.running")}</h2>
          <p className="max-w-prose text-ink-2">{t(isQueued ? "import.queued.text" : "import.running.text")}</p>
        </div>
      </div>
    </Card>
  );
}

/** Reasons after which the same file can simply be sent once more. */
const TRY_AGAIN = new Set(["interrupted", "internal", "file_missing", "expired"]);

function Failed({ batch, upload }: ContentProps) {
  const code = typeof batch.summary.code === "string" ? batch.summary.code : "internal";
  const params = (batch.summary.params ?? {}) as Readonly<Record<string, unknown>>;
  return (
    <>
      <Card>
        <div role="alert" className="flex items-start gap-3 py-1">
          <Icon name="alert" className="mt-0.5 size-6 text-danger" />
          <div className="min-w-0 space-y-1">
            <h2 className="text-title font-semibold">{t("import.failed")}</h2>
            <p className="max-w-prose">{errorText(new ApiError(0, code, params))}</p>
            <p className="text-small text-ink-3">{t("import.failed.unchanged")}</p>
          </div>
        </div>
        <div className="mt-4 flex flex-wrap gap-2.5">
          {TRY_AGAIN.has(code) && (
            <Again batch={batch} upload={upload} options={{}} isPrimary>
              {t("import.failed.again")}
            </Again>
          )}
          {code === "all_rows_failed" && isTable(batch.kind) && (
            <Again batch={batch} upload={upload} options={{ remap: true }} isPrimary>
              {t("import.duplicate.remap")}
            </Again>
          )}
          <OtherFile variant={TRY_AGAIN.has(code) || code === "all_rows_failed" ? "secondary" : "primary"} />
        </div>
      </Card>
      {batch.kind && <Problems batch={batch} kind={batch.kind} />}
    </>
  );
}

function Duplicate({ batch, upload }: ContentProps) {
  return (
    <Notice
      tone="warn"
      role="status"
      title={t("import.duplicate")}
      action={
        <>
          <Again batch={batch} upload={upload} options={{ force: true }}>
            {t("import.duplicate.force")}
          </Again>
          {isTable(batch.kind) && (
            <Again batch={batch} upload={upload} options={{ remap: true }}>
              {t("import.duplicate.remap")}
            </Again>
          )}
        </>
      }
    >
      {t("import.duplicate.text", { moment: formatDateTime(batch.finished_at ?? batch.created_at) })}
    </Notice>
  );
}

interface AgainProps extends ContentProps {
  options: UploadOptions;
  isPrimary?: boolean;
  children: ReactNode;
}

/** Sends the same file once more. It is still in the memory of the tab, or else the user finds it again. */
function Again({ batch, upload, options, isPrimary = false, children }: AgainProps) {
  const file = fileOf(batch.id);
  const variant = isPrimary ? "primary" : "secondary";
  const known: UploadOptions = { ...options, ...(batch.kind && { kind: batch.kind }) };
  if (file) {
    return (
      <Button variant={variant} className="w-full sm:w-fit" onClick={() => void upload.start(file, known)}>
        {children}
      </Button>
    );
  }
  return (
    <FileButton
      variant={variant}
      className="w-full sm:w-fit"
      onFiles={([chosen]) => {
        if (chosen) void upload.start(chosen, known);
      }}
    >
      {children}
    </FileButton>
  );
}

const OtherFile = ({ variant }: { variant: "primary" | "secondary" }) => (
  <Link to="/import" className={buttonClass(variant, "w-full sm:w-auto")}>
    <Icon name="import" className="size-5" />
    {t("import.next.other")}
  </Link>
);

/**
 * How the list was read, and a button that changes it. The answer is remembered for the next files: a list that was once
 * called a part would never let anybody go, and nobody would notice.
 */
function ReadAs({ batch, upload }: ContentProps) {
  const answer = readAs(batch.summary);
  if (!answer || (!answer.isPart && (answer.gone === 0 || batch.kind === "attendance"))) return null;
  const isAboutDays = batch.kind === "attendance";
  const title = !answer.isPart ? "import.next.full" : isAboutDays ? "import.next.part.attendance" : "import.next.part";
  const text = !answer.isPart
    ? "import.next.full.text"
    : isAboutDays
      ? "import.next.part.text.attendance"
      : "import.next.part.text";
  return (
    <Card title={t(title)}>
      <p className="mb-3 max-w-prose text-ink-2">
        {answer.isPart && answer.missing > 0 && `${tn("import.next.part.missing", answer.missing)} `}
        {t(text)}
      </p>
      <Again batch={batch} upload={upload} options={{ remap: true, step: "questions" }}>
        {t(fileOf(batch.id) ? "import.next.answer" : "import.next.answer_remap")}
      </Again>
    </Card>
  );
}

/** What usually follows a result: the next file, or the same one with the columns put right. */
function Next({ batch, upload }: ContentProps) {
  return (
    <>
      <div className="px-4 lg:px-0">
        <OtherFile variant="primary" />
      </div>
      <ReadAs batch={batch} upload={upload} />
      {isTable(batch.kind) && (
        <Card title={t("import.next.wrong")}>
          <p className="mb-3 max-w-prose text-ink-2">
            {t(batch.kind === "ads" ? "import.next.wrong.ads" : "import.next.wrong.text")}
          </p>
          <p className="mb-3 max-w-prose text-small text-ink-3">{t("import.next.wrong.left")}</p>
          <Again batch={batch} upload={upload} options={{ remap: true }}>
            {t(fileOf(batch.id) ? "import.duplicate.remap" : "import.next.remap")}
          </Again>
        </Card>
      )}
    </>
  );
}
