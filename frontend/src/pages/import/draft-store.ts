import { useEffect, useState } from "react";
import type { Preview } from "./api";
import { type Draft, restoreDraft } from "./mapping";

const keyOf = (batchId: number, kind: string) => `import-draft-${batchId}-${kind}`;

function read(key: string): Partial<Draft> | null {
  try {
    const text = sessionStorage.getItem(key);
    return text === null ? null : (JSON.parse(text) as Partial<Draft>);
  } catch {
    // No storage (Telegram in a frame), or somebody else's text: the wizard starts with the suggestions.
    return null;
  }
}

/**
 * The answers given so far, kept while the tab is open: "back" and a reload must not cost the work on 12 columns.
 * They hold names of columns and texts of a status, never the rows of the file.
 */
export function useDraft(batchId: number, preview: Preview) {
  const key = keyOf(batchId, preview.kind);
  const [draft, setDraft] = useState(() => restoreDraft(preview, read(key)));
  useEffect(() => {
    try {
      sessionStorage.setItem(key, JSON.stringify(draft));
    } catch {
      // Kept only as long as the page is open.
    }
  }, [key, draft]);
  const forget = () => {
    try {
      sessionStorage.removeItem(key);
    } catch {
      // Nothing was kept.
    }
  };
  return { draft, setDraft, forget };
}
