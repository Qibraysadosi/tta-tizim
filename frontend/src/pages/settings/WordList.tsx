import { type KeyboardEvent, useEffect, useId, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/icons";
import { t, tn } from "@/i18n";
import { cx } from "@/lib/cx";
import { tidy } from "./tidy";

interface WordListProps {
  label: string;
  hint?: string;
  words: readonly string[];
  onChange: (words: string[]) => void;
  error?: string | null;
  placeholder?: string;
  /** Longest text that the server takes. */
  maxLength?: number;
}

/** More than this are folded: a course may have forty spellings, and what stands below them must stay in sight. */
const SHOWN = 10;

const sameWord = (a: string, b: string) => a.toLowerCase() === b.toLowerCase();

/** Tells whether the mouse is held down; a tap on a phone ends with the same events. */
function useIsPressed() {
  const isPressed = useRef(false);
  useEffect(() => {
    const press = () => (isPressed.current = true);
    const release = () => (isPressed.current = false);
    window.addEventListener("mousedown", press, true);
    window.addEventListener("mouseup", release, true);
    return () => {
      window.removeEventListener("mousedown", press, true);
      window.removeEventListener("mouseup", release, true);
    };
  }, []);
  return isPressed;
}

/**
 * Words that mean the same: each with a cross to take it away, and a field for a new one. Several words can be pasted at
 * once, separated by commas or lines. A word that was typed but not added yet is taken when the field is left, so
 * "save" never forgets it.
 */
export function WordList(props: WordListProps) {
  const { label, hint, words, onChange, error, placeholder = t("settings.words.add"), maxLength = 255 } = props;
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const isPressed = useIsPressed();
  const [text, setText] = useState("");
  const [note, setNote] = useState<string | null>(null);
  const [showsAll, setShowsAll] = useState(false);
  /** Added since the list was opened: shown first, so that a folded list does not hide them. */
  const [added, setAdded] = useState<readonly string[]>([]);
  const ordered = [...words.filter((word) => added.includes(word)).reverse(), ...words.filter((word) => !added.includes(word))];
  const shown = showsAll ? ordered : ordered.slice(0, SHOWN);

  const add = (typed: string) => {
    const given = typed
      .split(/[,;\n]/)
      .map(tidy)
      .filter(Boolean);
    const [known, fresh] = [
      given.filter((word) => words.some((old) => sameWord(old, word))),
      given.filter((word) => !words.some((old) => sameWord(old, word))),
    ];
    setNote(known[0] === undefined ? null : t("settings.words.known", { word: known[0] }));
    if (fresh.length > 0) {
      // At the end: in the words of a lead card the one that stands earlier wins.
      onChange([...new Set([...words, ...fresh])]);
      setAdded([...added, ...fresh]);
    }
    setText("");
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key !== "Enter") return;
    // Enter adds the word; it must not send the whole form.
    event.preventDefault();
    add(text);
  };

  const onBlur = () => {
    if (!text.trim()) return;
    if (!isPressed.current) {
      add(text);
      return;
    }
    // Left by pressing a button. The list grows and may push that button away from under the pointer, and the click
    // would miss it: the word is taken as soon as the button is released, still before the click.
    const release = () => {
      flushSync(() => {
        add(text);
      });
    };
    window.addEventListener("mouseup", release, { capture: true, once: true });
  };

  const describedBy = error ? `${id}-error` : hint ? `${id}-hint` : undefined;
  return (
    <div data-invalid={error ? true : undefined}>
      <label htmlFor={id} className="mb-1.5 block text-small font-medium text-ink-2">
        {label}
      </label>
      {hint && (
        <p id={`${id}-hint`} className="mb-2 text-small text-ink-3">
          {hint}
        </p>
      )}
      <div className="flex gap-2">
        <input
          ref={input}
          id={id}
          value={text}
          maxLength={maxLength}
          placeholder={placeholder}
          autoComplete="off"
          autoCapitalize="none"
          enterKeyHint="done"
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className={cx(
            "h-12 min-w-0 flex-1 rounded-control border bg-sheet px-3 text-[1rem] text-ink placeholder:text-ink-3 lg:h-10 lg:text-body",
            error ? "border-danger" : "border-rule-strong",
          )}
          onChange={(event) => {
            setNote(null);
            const typed = event.target.value;
            if (/[,;\n]/.test(typed) && typed.replace(/[,;\s]/g, "")) add(typed);
            else setText(typed);
          }}
          onKeyDown={onKeyDown}
          onBlur={onBlur}
        />
        <Button
          onClick={() => {
            // Pressed with a mouse, the word is in the list already.
            if (text.trim()) add(text);
            input.current?.focus();
          }}
        >
          {t("action.add")}
        </Button>
      </div>
      <p aria-live="polite" className={note ? "mt-1.5 text-small text-ink-2" : undefined}>
        {note}
      </p>
      {error && (
        <p id={`${id}-error`} className="mt-1.5 flex gap-1.5 text-small text-danger">
          <Icon name="alert" className="mt-px size-4" />
          {error}
        </p>
      )}
      {words.length > 0 && (
        <ul aria-label={label} className="mt-3 flex flex-wrap gap-2">
          {shown.map((word) => (
            <li
              key={word}
              className="flex max-w-full items-center rounded-control border border-rule bg-sunken pl-2.5 text-small"
            >
              <span className="min-w-0 py-1.5 [overflow-wrap:anywhere]">{word}</span>
              <button
                type="button"
                aria-label={t("settings.words.remove", { word })}
                title={t("settings.words.remove", { word })}
                onClick={() => onChange(words.filter((other) => other !== word))}
                className="flex size-10 shrink-0 items-center justify-center rounded-control text-ink-3 hover:text-danger lg:size-8"
              >
                <Icon name="close" className="size-4" strokeWidth={2.25} />
              </button>
            </li>
          ))}
          {words.length > SHOWN && (
            <li>
              <Button variant="ghost" className="min-h-10 px-2.5 text-small lg:min-h-8" onClick={() => setShowsAll(!showsAll)}>
                {showsAll ? t("settings.words.less") : tn("settings.words.more", words.length - SHOWN)}
              </Button>
            </li>
          )}
        </ul>
      )}
    </div>
  );
}
