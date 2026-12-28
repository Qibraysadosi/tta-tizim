import { useEffect, useRef } from "react";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { Icon } from "./icons";
import { IconButton } from "./IconButton";

interface SearchInputProps {
  label: string;
  /** Text at first. A later change (all filters cleared, "back") is shown too, but never while somebody is typing. */
  defaultValue?: string;
  onSearch: (text: string) => void;
  /** Pause after the last key before `onSearch` is called; use about 350 ms when it asks the server. */
  delay?: number;
  className?: string;
}

export function SearchInput({ label, defaultValue = "", onSearch, delay = 0, className }: SearchInputProps) {
  const input = useRef<HTMLInputElement>(null);
  const timer = useRef(0);
  // The handler of today, not that of the moment of typing: a filter may have been tapped during the pause, and an old
  // handler would write the address without it.
  const search = useRef(onSearch);
  useEffect(() => {
    search.current = onSearch;
  }, [onSearch]);

  useEffect(() => () => clearTimeout(timer.current), []);

  useEffect(() => {
    if (input.current && input.current !== document.activeElement) input.current.value = defaultValue;
  }, [defaultValue]);

  const ask = (text: string, wait: number) => {
    clearTimeout(timer.current);
    if (wait === 0) onSearch(text);
    else timer.current = window.setTimeout(() => search.current(text), wait);
  };

  const clear = () => {
    if (!input.current) return;
    input.current.value = "";
    input.current.focus();
    ask("", 0);
  };

  return (
    <div className={cx("relative", className)}>
      <input
        ref={input}
        type="text"
        role="searchbox"
        enterKeyHint="search"
        autoComplete="off"
        autoCorrect="off"
        spellCheck={false}
        aria-label={label}
        placeholder={label}
        defaultValue={defaultValue}
        className="peer h-11 w-full rounded-control border border-rule-strong bg-sheet pl-10 pr-11 text-[1rem] text-ink placeholder:text-ink-3 lg:h-10 lg:text-body"
        onChange={(event) => ask(event.target.value, delay)}
        onKeyDown={(event) => {
          if (event.key === "Enter") ask(event.currentTarget.value, 0);
        }}
      />
      <Icon name="search" className="pointer-events-none absolute left-3 top-1/2 size-5 -translate-y-1/2 text-ink-3" />
      <IconButton
        icon="close"
        label={t("action.clear_search")}
        className="absolute right-0 top-0 peer-placeholder-shown:hidden"
        onClick={clear}
      />
    </div>
  );
}
