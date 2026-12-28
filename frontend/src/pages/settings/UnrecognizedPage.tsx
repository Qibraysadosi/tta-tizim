import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/api/client";
import { ApiError } from "@/api/errors";
import type { Schema } from "@/api/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { CounterTabs } from "@/components/ui/CounterTabs";
import { Dialog } from "@/components/ui/Dialog";
import { TextField } from "@/components/ui/fields";
import { Icon } from "@/components/ui/icons";
import { SearchInput } from "@/components/ui/SearchInput";
import { LoadingRows } from "@/components/ui/Skeleton";
import { EmptyState, QueryView } from "@/components/ui/states";
import { usePageParams } from "@/hooks/usePageParams";
import { t, tn } from "@/i18n";
import { formatDay } from "@/lib/format";
import {
  refusalText,
  SETTINGS,
  type UnknownText,
  type Unrecognized,
  useChange,
  useCourses,
  useDistricts,
  useOperators,
  useUnrecognized,
} from "./api";
import { matchesSearch } from "./search";
import { SettingsFrame } from "./SettingsFrame";
import { tidy } from "./tidy";
import { useOpenedEntry } from "./useOpenedEntry";

type Kind = (Schema<"AssignText"> | Schema<"AssignOperator">)["kind"];

const KINDS: readonly Kind[] = ["course", "district", "operator"];
/** In the address: /sozlamalar/tanilmaganlar?tur=tumanlar, as the result of an import links to it. */
const NAMES: Record<Kind, string> = { course: "kurslar", district: "tumanlar", operator: "odamlar" };
const LISTS: Record<Kind, keyof Unrecognized> = { course: "courses", district: "districts", operator: "operators" };

const LIMIT = 100;

/** Texts and people that the panel could not place: one tap, one choice, and the old data follow (TZ 4.4). */
export default function UnrecognizedPage() {
  const [params, change] = usePageParams();
  const kind = KINDS.find((name) => NAMES[name] === params.get("tur")) ?? "course";
  const query = useUnrecognized(LIMIT);
  const opened = useOpenedEntry();
  const unknown = query.data?.[LISTS[kind]].items.find(({ key }) => key === opened.id) ?? null;
  return (
    <SettingsFrame title={t("settings.page.unrecognized")} intro={t("settings.unknown.intro")}>
      <Card flush>
        <CounterTabs
          label={t("settings.unknown.tabs")}
          value={kind}
          onChange={(next) => change({ tur: next === "course" ? null : NAMES[next], id: null })}
          tabs={KINDS.map((name) => ({
            value: name,
            label: t(`settings.unknown.${name}`),
            count: query.data?.[LISTS[name]].total ?? null,
          }))}
        />
        <QueryView query={query}>
          {(all) => <TextList kind={kind} list={all[LISTS[kind]]} linkTo={opened.linkTo} />}
        </QueryView>
      </Card>
      <Dialog open={unknown !== null} onClose={opened.close} title={unknown ? `«${unknown.text}»` : ""}>
        {unknown && <Picker kind={kind} unknown={unknown} onDone={opened.close} />}
      </Dialog>
    </SettingsFrame>
  );
}

interface TextListProps {
  kind: Kind;
  list: Schema<"UnrecognizedTexts">;
  linkTo: (key: string) => string;
}

function TextList({ kind, list, linkTo }: TextListProps) {
  if (list.items.length === 0) {
    return (
      <div className="px-4 lg:px-5">
        <EmptyState icon="check" title={t(`settings.unknown.none.${kind}`)} text={t("settings.unknown.none.text")} />
      </div>
    );
  }
  return (
    <>
      <ul className="border-t border-rule">
        {list.items.map((item) => (
          <li key={item.key} className="border-b border-rule last:border-b-0">
            <Link
              to={linkTo(item.key)}
              preventScrollReset
              className="flex min-h-14 items-center gap-3 px-4 py-2.5 hover:bg-sunken focus-visible:-outline-offset-2 active:bg-sunken lg:px-5"
            >
              <span className="min-w-0 flex-1">
                <span className="block font-semibold [overflow-wrap:anywhere]">«{item.text}»</span>
                <span className="block text-small text-ink-3">
                  {`${tn(`settings.unknown.count.${kind}`, item.count)}, ${t("settings.unknown.last", { day: formatDay(item.last_day) })}`}
                </span>
              </span>
              <Icon name="chevron-right" className="size-4 text-ink-3" />
            </Link>
          </li>
        ))}
      </ul>
      <div className="space-y-2 border-t border-rule px-4 py-3 text-small text-ink-3 lg:px-5">
        {list.total > list.items.length && <p>{tn("settings.unknown.more", list.total - list.items.length)}</p>}
        {kind !== "operator" && <p>{t(`settings.unknown.not_a_${kind}`)}</p>}
      </div>
    </>
  );
}

interface PickerProps {
  kind: Kind;
  unknown: UnknownText;
  onDone: () => void;
}

interface Target {
  id: number;
  name: string;
  /** Heading above the target. */
  group?: string;
  note?: string;
}

/** What the text means: a tap on the right name is the whole answer. */
function Picker({ kind, unknown, onDone }: PickerProps) {
  const assign = useChange(
    (body: Schema<"AssignText"> | Schema<"AssignOperator">) =>
      api.post<Schema<"Named">>(`${SETTINGS}/unrecognized/assign`, body),
    {
      done: ({ name }) => t("settings.unknown.assigned", { text: unknown.text, name }),
      onSaved: onDone,
    },
  );
  const pick = (target: number | null, newName?: string) => {
    if (kind === "operator") {
      assign.mutate({
        kind,
        key: unknown.key,
        target_id: target,
        ...(newName && { display_name: newName }),
      });
    } else if (target !== null) {
      assign.mutate({ kind, key: unknown.key, target_id: target });
    }
  };
  const isGone = assign.error instanceof ApiError && assign.error.status === 404;
  return (
    <div>
      <div className="space-y-1 px-4 pt-3.5 sm:px-5">
        <h3 className="font-semibold">{t(`settings.unknown.pick.${kind}`)}</h3>
        <p className="text-small text-ink-3">{t(`settings.unknown.pick.undo.${kind}`)}</p>
        {assign.isError && (
          <p role="alert" className="rounded-control bg-danger-soft px-3 py-2.5 text-danger">
            {isGone ? t("settings.unknown.gone") : refusalText(assign.error)}
          </p>
        )}
      </div>
      <div aria-busy={assign.isPending || undefined} className={assign.isPending ? "pointer-events-none opacity-50" : undefined}>
        {kind === "course" && <CourseTargets onPick={pick} />}
        {kind === "district" && <DistrictTargets onPick={pick} />}
        {kind === "operator" && <OperatorTargets unknown={unknown} onPick={pick} isBusy={assign.isPending} />}
      </div>
    </div>
  );
}

function TargetList({ targets, onPick }: { targets: readonly Target[]; onPick: (id: number) => void }) {
  return (
    <ul className="mt-3 border-t border-rule">
      {targets.map(({ id, name, group, note }, index) => (
        <li key={id}>
          {group && targets[index - 1]?.group !== group && (
            <p className="border-b border-rule bg-sunken px-4 py-1.5 text-small font-semibold text-ink-2 sm:px-5">{group}</p>
          )}
          <button
            type="button"
            onClick={() => onPick(id)}
            className="flex min-h-12 w-full items-center gap-3 border-b border-rule px-4 text-left font-medium hover:bg-accent-soft focus-visible:-outline-offset-2 active:bg-accent-soft sm:px-5"
          >
            <span className="min-w-0 flex-1">{name}</span>
            {note && <Badge>{note}</Badge>}
          </button>
        </li>
      ))}
    </ul>
  );
}

function CourseTargets({ onPick }: { onPick: (id: number) => void }) {
  const query = useCourses();
  return (
    <QueryView query={query} loading={<LoadingRows />}>
      {(courses) => (
        <TargetList targets={courses.filter(({ is_active: isActive }) => isActive)} onPick={onPick} />
      )}
    </QueryView>
  );
}

function DistrictTargets({ onPick }: { onPick: (id: number) => void }) {
  const query = useDistricts();
  const [text, setText] = useState("");
  const targets = useMemo(() => {
    const districts = query.data ?? [];
    const regions = [...new Set(districts.map(({ region }) => region))];
    return districts
      .filter((row) => row.is_active && matchesSearch(row, text))
      .map(({ id, name, region }) => ({ id, name, group: region }))
      .sort((a, b) => regions.indexOf(a.group) - regions.indexOf(b.group));
  }, [query.data, text]);
  return (
    <>
      <div className="px-4 pt-3 sm:px-5">
        <SearchInput label={t("settings.unknown.search.district")} onSearch={setText} />
      </div>
      <QueryView query={query} loading={<LoadingRows />}>
        {() =>
          targets.length > 0 ? (
            <TargetList targets={targets} onPick={onPick} />
          ) : (
            <p className="px-4 py-6 text-ink-2 sm:px-5">{t("filter.nothing")}</p>
          )
        }
      </QueryView>
    </>
  );
}

interface OperatorTargetsProps {
  unknown: UnknownText;
  onPick: (id: number | null, newName?: string) => void;
  isBusy: boolean;
}

function OperatorTargets({ unknown, onPick, isBusy }: OperatorTargetsProps) {
  const query = useOperators();
  const [name, setName] = useState(unknown.text);
  const isNamed = name.trim().length > 0;
  return (
    <>
      <form
        className="mx-4 mt-3 space-y-3 rounded-control border border-rule-strong px-3.5 py-3.5 sm:mx-5"
        onSubmit={(event) => {
          event.preventDefault();
          if (isNamed) onPick(null, tidy(name));
        }}
      >
        <p className="font-semibold">{t("settings.unknown.new_operator")}</p>
        <TextField
          label={t("settings.unknown.new_operator.name")}
          value={name}
          maxLength={120}
          hint={t("settings.unknown.new_operator.text")}
          error={isNamed ? null : t("settings.empty_person")}
          onChange={(event) => setName(event.target.value)}
        />
        <Button type="submit" variant="primary" className="w-full" busy={isBusy}>
          {t("settings.unknown.new_operator")}
        </Button>
      </form>
      <h4 className="px-4 pt-5 font-semibold sm:px-5">{t("settings.unknown.known_operators")}</h4>
      <QueryView query={query} loading={<LoadingRows />}>
        {(operators) => (
          <TargetList
            targets={operators.map(({ id, display_name: shown, is_active: isActive }) => ({
              id,
              name: shown,
              note: isActive ? undefined : t("settings.operators.left"),
            }))}
            onPick={(id) => onPick(id)}
          />
        )}
      </QueryView>
    </>
  );
}
