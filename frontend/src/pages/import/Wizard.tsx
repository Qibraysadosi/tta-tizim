import { type ReactNode, useRef, useState } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { errorText } from "@/api/errors";
import { useApiQuery } from "@/api/query";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ChoiceCards } from "@/components/ui/ChoiceCards";
import { Select, TextField } from "@/components/ui/fields";
import { Icon } from "@/components/ui/icons";
import { QueryCards } from "@/components/ui/states";
import { hasMessage, t, tn, type MessageKey } from "@/i18n";
import { cx } from "@/lib/cx";
import { type BatchDetail, IMPORTS, type Preview, useMapping } from "./api";
import { fieldName, statusName } from "./describe";
import { useDraft } from "./draft-store";
import { KindChange } from "./KindChoice";
import {
  codeOf,
  type Column,
  columnProblems,
  dayColumns,
  type Draft,
  type Field,
  firstStep,
  isWholeNumber,
  openQuestions,
  openTexts,
  previewQuery,
  type StatusField,
  toAnswer,
  unusedColumns,
} from "./mapping";

type Step = "columns" | "values" | "questions";

/** Asks which column is what, what the texts of the status mean, and the questions of this kind of file. */
export function Wizard({ batch }: { batch: BatchDetail }) {
  const path = `${IMPORTS}/${batch.id}/preview`;
  const first = useApiQuery<Preview>(path, { staleTime: Infinity });
  return (
    <QueryCards query={first}>
      {(preview) => <WizardSteps key={preview.kind} batch={batch} path={path} first={preview} />}
    </QueryCards>
  );
}

interface StepsProps {
  batch: BatchDetail;
  path: string;
  /** The first answer: its suggestions fill the draft. Later ones only bring the texts of a newly chosen column. */
  first: Preview;
}

function WizardSteps({ batch, path, first }: StepsProps) {
  const { draft, setDraft, forget } = useDraft(batch.id, first);
  const statusFields = first.fields.filter(({ kind }) => kind === "status").map(({ name }) => name);
  const picks = previewQuery(draft.columns, statusFields);
  const suggested = previewQuery(
    Object.fromEntries(first.fields.map(({ name, suggested: key }) => [name, key ?? undefined])) as Draft["columns"],
    statusFields,
  );
  const latest = useApiQuery<Preview>(picks === suggested ? path : `${path}?${picks}`, { staleTime: Infinity });
  const preview: Preview = { ...first, value_fields: latest.data?.value_fields ?? first.value_fields };
  const hasTexts = statusFields.some((name) => draft.columns[name] !== undefined);

  const steps: Step[] = [
    "columns",
    ...(hasTexts && preview.value_fields.some(({ values }) => values.length > 0) ? (["values"] as const) : []),
    ...(Object.keys(preview.options).length > 0 ? (["questions"] as const) : []),
  ];
  const [params] = useSearchParams();
  const location = useLocation();
  const navigate = useNavigate();
  const asked = params.get("step") ?? firstStep(first);
  const position = Math.max(
    0,
    steps.findIndex((step) => step === asked),
  );
  const step = steps[position] ?? "columns";
  const isLast = position === steps.length - 1;

  const problems = columnProblems(first.fields, draft.columns);
  const hasProblems = Object.keys(problems).length > 0;
  const open = openQuestions(first, draft.options);
  const [showsProblems, setShowsProblems] = useState(false);
  const mapping = useMapping(batch.id);
  const form = useRef<HTMLFormElement>(null);

  // Every step is a place of its own in the history: the "back" of the phone leads to the step before. `depth` counts
  // them, so that they can be left all at once.
  const depth = (location.state as { depth?: number } | null)?.depth ?? 0;
  // The other parameters stay: without `columns` the page would show the question from which the user came here.
  const addressOf = (name: Step) => {
    const next = new URLSearchParams(params);
    next.set("step", name);
    return `?${next.toString()}`;
  };
  const go = (to: number) => {
    const next = steps[to];
    if (next) void navigate(addressOf(next), { state: { depth: depth + 1 } });
  };
  const goBack = () => {
    if (depth > 0) void navigate(-1);
    // The wizard was opened at this step, or the address was copied: the step before is not in the history.
    else void navigate(addressOf(steps[position - 1] ?? "columns"), { replace: true });
  };
  const finish = () => {
    forget();
    // From the result one step back is the page before the wizard, not a question that is answered already.
    if (depth > 0) void navigate(-depth);
  };
  const next = () => {
    const isStuck = hasProblems || (isLast && open.length > 0);
    // Marked after an attempt, not on arrival: the next step starts without anything in red.
    setShowsProblems(isStuck);
    if (hasProblems && step !== "columns") go(0);
    if (isStuck) {
      // The button stays at the bottom of the phone; the column in red may be ten fields above it.
      requestAnimationFrame(() => form.current?.querySelector("[aria-invalid=true]")?.scrollIntoView({ block: "center" }));
      return;
    }
    if (isLast) mapping.mutate(toAnswer(preview, draft), { onSuccess: finish });
    else go(position + 1);
  };

  return (
    <form
      ref={form}
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        next();
      }}
      className="flex flex-col gap-3 lg:gap-5"
    >
      <Card>
        {steps.length > 1 && <Progress step={position + 1} total={steps.length} />}
        {step === "columns" && (
          <ColumnsStep
            preview={first}
            draft={draft}
            onChange={setDraft}
            problems={showsProblems ? problems : {}}
            footer={batch.kind && <KindChange batchId={batch.id} current={batch.kind} />}
          />
        )}
        {step === "values" && <ValuesStep preview={preview} draft={draft} onChange={setDraft} />}
        {step === "questions" && (
          <QuestionsStep preview={first} draft={draft} onChange={setDraft} open={showsProblems ? open : []} />
        )}
      </Card>
      {/* Within reach of the thumb: most answers are right already, and the list of columns is long */}
      <div className="sticky bottom-[calc(var(--bottomnav-height)+var(--safe-bottom))] z-10 -mb-3 border-t border-rule bg-sheet px-4 py-3 lg:static lg:m-0 lg:border-0 lg:bg-transparent lg:p-0">
        {showsProblems && (hasProblems || (isLast && open.length > 0)) && (
          <p role="alert" className="mb-2.5 flex items-center gap-2 font-medium text-danger">
            <Icon name="alert" className="size-4" />
            {t("import.wizard.fix")}
          </p>
        )}
        {[mapping.error, latest.error].map(
          (error, index) =>
            error && (
              <p key={index} role="alert" className="mb-2.5 rounded-control bg-danger-soft px-3 py-2.5 text-danger">
                {errorText(error)}
              </p>
            ),
        )}
        <div className="flex gap-2.5">
          {position > 0 && (
            <Button className="flex-1 lg:flex-none" onClick={goBack}>
              {t("import.wizard.back")}
            </Button>
          )}
          <Button
            type="submit"
            variant="primary"
            icon={isLast ? "import" : undefined}
            className="flex-[2] lg:flex-none"
            busy={mapping.isPending || latest.isPlaceholderData}
          >
            {t(isLast ? "import.wizard.start" : "import.wizard.next")}
          </Button>
        </div>
      </div>
    </form>
  );
}

function Progress({ step, total }: { step: number; total: number }) {
  return (
    <div className="mb-4">
      <p className="mb-1.5 text-small font-medium text-ink-3">{t("import.wizard.progress", { step, total })}</p>
      <div aria-hidden="true" className="flex gap-1">
        {Array.from({ length: total }, (_, index) => (
          <span key={index} className={cx("h-1.5 flex-1 rounded-full", index < step ? "bg-accent" : "bg-rule")} />
        ))}
      </div>
    </div>
  );
}

function StepTitle({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="mb-4 space-y-1">
      <h2 className="text-title font-semibold">{title}</h2>
      {children && <p className="max-w-prose text-ink-2">{children}</p>}
    </div>
  );
}

const SAMPLE_COUNT = 3;
const SAMPLE_LENGTH = 40;

const shorten = (text: string) => (text.length > SAMPLE_LENGTH ? `${text.slice(0, SAMPLE_LENGTH)}…` : text);

interface StepProps {
  preview: Preview;
  draft: Draft;
  onChange: (update: (draft: Draft) => Draft) => void;
}

interface ColumnsStepProps extends StepProps {
  problems: ReturnType<typeof columnProblems>;
  footer: ReactNode;
}

function ColumnsStep({ preview, draft, onChange, problems, footer }: ColumnsStepProps) {
  const { kind, fields, headers, saved_mapping: isSaved } = preview;
  // Sorted by the first suggestion and not by the present choice: a field must not jump while it is being changed.
  const isFound = ({ suggested, required }: Field) => suggested !== null || required;
  const found = fields.filter(isFound);
  const missing = fields.filter((field) => !isFound(field));
  const unused = unusedColumns(preview, draft.columns);
  const days = dayColumns(preview, draft.columns);

  const choose = (name: string, key: string) =>
    onChange((current) => {
      const others = Object.fromEntries(Object.entries(current.columns).filter(([field]) => field !== name));
      return { ...current, columns: key ? { ...others, [name]: key } : others };
    });

  const list = (some: readonly Field[]) => (
    <ul className="grid gap-x-8 gap-y-5 lg:grid-cols-2">
      {some.map((field) => (
        <li key={field.name}>
          <ColumnField
            kind={kind}
            field={field}
            headers={headers}
            chosen={draft.columns[field.name]}
            problem={describeProblem(kind, problems[field.name])}
            onChoose={(key) => choose(field.name, key)}
          />
        </li>
      ))}
    </ul>
  );

  return (
    <>
      <StepTitle title={t("import.wizard.columns")}>
        {t(isSaved ? "import.wizard.columns.saved" : "import.wizard.columns.text")}
      </StepTitle>
      {list(found)}
      {missing.length > 0 && (
        <section className="mt-7 border-t border-rule pt-5">
          <h3 className="font-semibold">{t("import.wizard.missing")}</h3>
          <p className="mb-4 text-small text-ink-2">{t("import.wizard.missing.text")}</p>
          {list(missing)}
        </section>
      )}
      {days.length > 0 && (
        <p className="mt-6 flex gap-2 border-t border-rule pt-4 text-small text-ink-2">
          <Icon name="check" className="mt-px size-4 text-success" />
          {tn("import.wizard.days", days.length, { first: days[0]?.title ?? "", last: days.at(-1)?.title ?? "" })}
        </p>
      )}
      {unused.length > 0 && (
        <p className="mt-6 border-t border-rule pt-4 text-small text-ink-3 [overflow-wrap:anywhere]">
          {t("import.wizard.unused", { names: unused.map(({ title }) => `«${title}»`).join(", ") })}
        </p>
      )}
      <div className="mt-3">{footer}</div>
    </>
  );
}

function describeProblem(kind: string, problem: ReturnType<typeof columnProblems>[string] | undefined): string | null {
  if (!problem) return null;
  return problem.kind === "required"
    ? t("import.wizard.required_missing")
    : t("import.wizard.used_twice", { field: fieldName(kind, problem.field) });
}

interface ColumnFieldProps {
  kind: string;
  field: Field;
  headers: readonly Column[];
  chosen: string | undefined;
  problem: string | null;
  onChoose: (key: string) => void;
}

function ColumnField({ kind, field, headers, chosen, problem, onChoose }: ColumnFieldProps) {
  const column = headers.find(({ key }) => key === chosen);
  const samples = column?.samples.filter(Boolean).slice(0, SAMPLE_COUNT).map(shorten) ?? [];
  const hint = `import.field_hint.${kind}.${field.name}`;
  const label = fieldName(kind, field.name);
  return (
    <Select
      label={field.required ? `${label} (${t("import.wizard.required")})` : label}
      value={chosen ?? ""}
      error={problem}
      hint={
        column
          ? samples.length > 0
            ? t("import.wizard.samples", { samples: samples.join(", ") })
            : t("import.wizard.empty_column")
          : hasMessage(hint) && t(hint)
      }
      onChange={(event) => onChoose(event.target.value)}
      options={[
        { value: "", label: t("import.wizard.no_column") },
        ...headers.map(({ key, title }) => ({ value: key, label: title || key })),
      ]}
    />
  );
}

/** The value of the option "I do not know"; no code of the API is empty. */
const UNKNOWN = "";

function ValuesStep({ preview, draft, onChange }: StepProps) {
  const open = openTexts(draft, preview.value_fields);
  return (
    <>
      <StepTitle title={t("import.wizard.values")} />
      {preview.value_fields.map((status) => {
        const { field, header, values } = status;
        const fresh = values.filter(({ is_new: isNew }) => isNew);
        const known = values.filter(({ is_new: isNew }) => !isNew);
        const isMixed = preview.saved_mapping && fresh.length > 0 && known.length > 0;
        const list = (texts: StatusField["values"]) => (
          <ValueList status={status} values={texts} draft={draft} onChange={onChange} />
        );
        return (
          <section key={field} className="[&+&]:mt-7">
            <p className="mb-4 max-w-prose text-ink-2">
              {t(isMixed ? "import.wizard.values.new" : "import.wizard.values.text", {
                column: preview.headers.find(({ key }) => key === header)?.title ?? header,
              })}
            </p>
            {isMixed ? (
              <>
                {list(fresh)}
                <h3 className="mb-4 mt-7 border-t border-rule pt-5 font-semibold">{t("import.wizard.values.known")}</h3>
                {list(known)}
              </>
            ) : (
              list(values)
            )}
          </section>
        );
      })}
      {open > 0 && (
        <p className="mt-6 flex gap-2 border-t border-rule pt-4 text-small text-ink-2">
          <Icon name="info" className="mt-px size-4" />
          {tn("import.wizard.values.open", open)}
        </p>
      )}
    </>
  );
}

interface ValueListProps extends Pick<StepProps, "draft" | "onChange"> {
  status: StatusField;
  values: StatusField["values"];
}

/** Texts of the file, each with the statuses it may mean. */
function ValueList({ status: { field, codes }, values, draft, onChange }: ValueListProps) {
  const choose = (raw: string, code: string) =>
    onChange((current) => ({
      ...current,
      codes: { ...current.codes, [field]: { ...current.codes[field], [raw]: code === UNKNOWN ? null : code } },
    }));
  return (
    <ul className="grid gap-x-8 gap-y-5 lg:grid-cols-2">
      {values.map((value) => (
        <li key={value.raw}>
          <Select
            label={`«${value.raw}»`}
            value={codeOf(draft, field, value) ?? UNKNOWN}
            hint={tn(value.is_new ? "import.wizard.value.count_new" : "import.wizard.value.count", value.count)}
            onChange={({ target }) => choose(value.raw, target.value)}
            options={[
              ...codes.map((code) => ({ value: code, label: statusName(code) })),
              { value: UNKNOWN, label: t("import.wizard.value.none") },
            ]}
          />
        </li>
      ))}
    </ul>
  );
}

/** Attendance counts days, the lists count people. */
const isAboutDays = (kind: string) => kind === "attendance";

interface QuestionsStepProps extends StepProps {
  /** Questions to be marked, because the user wanted to go on without an answer. */
  open: readonly string[];
}

function QuestionsStep({ preview, draft, onChange, open }: QuestionsStepProps) {
  const names = Object.keys(preview.options);
  const set = (name: string, value: boolean | number) =>
    onChange((current) => ({ ...current, options: { ...current.options, [name]: value } }));
  return (
    <>
      <StepTitle title={names.length === 1 ? t("import.wizard.question") : tn("import.wizard.questions", names.length)} />
      <div className="space-y-6">
        {names.map((name) => (
          <Question
            key={name}
            kind={preview.kind}
            name={name}
            // A number has a suggestion of its own; a missing answer is a question that has to be read.
            value={draft.options[name] ?? null}
            isNumber={typeof preview.options[name] === "number"}
            isOpen={open.includes(name)}
            onChange={(next) => set(name, next)}
          />
        ))}
      </div>
    </>
  );
}

interface QuestionProps {
  kind: string;
  name: string;
  value: boolean | number | null;
  isNumber: boolean;
  isOpen: boolean;
  onChange: (value: boolean | number) => void;
}

function Question({ kind, name, value, isNumber, isOpen, onChange }: QuestionProps) {
  if (isNumber) {
    const isKnown = name === "lesson_hours";
    return (
      <NumberQuestion
        label={isKnown ? t("import.option.lesson_hours") : t("import.option.unknown", { name })}
        hint={isKnown ? t("import.option.lesson_hours.text") : undefined}
        unit={isKnown ? t("import.option.hours") : undefined}
        value={typeof value === "number" ? value : NaN}
        onChange={onChange}
      />
    );
  }
  const group = isAboutDays(kind) ? "days" : "people";
  const text = (part: string) => t(`import.option.full_snapshot.${group}${part}` as MessageKey);
  const isKnown = name === "full_snapshot";
  return (
    <div>
      <ChoiceCards
        showLabel
        label={isKnown ? text("") : t("import.option.unknown", { name })}
        value={value === null ? null : value ? "yes" : "no"}
        onChange={(answer) => onChange(answer === "yes")}
        choices={[
          { value: "yes", label: isKnown ? text(".yes") : t("import.question.yes"), text: isKnown && text(".yes.text") },
          { value: "no", label: isKnown ? text(".no") : t("import.question.no"), text: isKnown && text(".no.text") },
        ]}
      />
      {isKnown && !isOpen && (
        <p className="mt-2 max-w-prose text-small text-ink-3">{t("import.option.remembered")}</p>
      )}
      {isOpen && (
        <p className="mt-2 flex gap-1.5 text-small text-danger">
          <Icon name="alert" className="mt-px size-4" />
          {t("import.option.choose")}
        </p>
      )}
    </div>
  );
}

interface NumberQuestionProps {
  label: string;
  hint?: string;
  unit?: string;
  value: number;
  onChange: (value: number) => void;
}

/** The API takes only whole numbers above zero. Any other text makes the answer NaN, which the wizard does not send. */
function NumberQuestion({ label, hint, unit, value, onChange }: NumberQuestionProps) {
  const [text, setText] = useState(Number.isNaN(value) ? "" : String(value));
  return (
    <TextField
      label={label}
      hint={hint}
      unit={unit}
      inputMode="numeric"
      className="!w-24"
      value={text}
      error={isWholeNumber(value) ? null : t("import.option.whole_number")}
      onChange={({ target }) => {
        setText(target.value);
        onChange(/^\d{1,3}$/.test(target.value.trim()) ? Number(target.value) : NaN);
      }}
    />
  );
}
