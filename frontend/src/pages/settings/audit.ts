/** Lines of the audit trail in words. The server writes codes and values, never sentences (backend/app/services/audit.py). */
import type { Schema } from "@/api/types";
import { errorText, ApiError } from "@/api/errors";
import { hasMessage, t, type MessageKey } from "@/i18n";
import { isDay } from "@/lib/dates";
import { formatDate, formatNumber, formatPercent } from "@/lib/format";

export type AuditEntry = Schema<"AuditEntry">;

export interface AuditLine {
  text: string;
  /** What exactly was changed: "yozilishlari: qo'shildi: «komp»". */
  details: string[];
  /** Somebody tried to get in and failed: worth a look. */
  isWarning: boolean;
}

type Values = Readonly<Record<string, unknown>>;

const isRecord = (value: unknown): value is Values => typeof value === "object" && value !== null && !Array.isArray(value);
const text = (value: unknown): string => (typeof value === "string" || typeof value === "number" ? String(value) : "");
const words = (value: unknown): string[] => (Array.isArray(value) ? value.map(text).filter(Boolean) : []);
const list = (texts: readonly string[]) => texts.map((word) => `«${word}»`).join(", ");

const kindName = (kind: unknown): string => {
  const key = `source.${text(kind)}`;
  return hasMessage(key) ? t(key) : t("import.kind.unknown");
};

/** Two sections have names of their own: the parts of a card, and one number of days for every source. */
function fieldName(name: string, section: string | null): string {
  const own =
    section === "cards"
      ? `settings.cards.${name}`
      : section === "freshness"
        ? `source.${name.replace(/_days$/, "")}`
        : "";
  const key = [own, `settings.audit.field.${name}`].find(hasMessage);
  return key ? t(key) : name;
}

const PERCENT_FIELDS = new Set(["exact_threshold", "check_threshold"]);

/** A value as people read it; lists and tables are too long for a line and get null. */
function shortValue(field: string, value: unknown): string | null {
  if (value === null || value === "") return t("settings.audit.empty_value");
  if (typeof value === "boolean") return t(value ? "settings.audit.yes" : "settings.audit.no");
  if (typeof value === "number") return PERCENT_FIELDS.has(field) ? formatPercent(value) : formatNumber(value, 2);
  if (typeof value !== "string") return null;
  if (isDay(value)) return formatDate(value);
  return /^\d{2}:\d{2}:\d{2}$/.test(value) ? value.slice(0, 5) : `«${value}»`;
}

function changeLines(changes: unknown, section: string | null = null): string[] {
  if (!isRecord(changes)) return [];
  return Object.entries(changes).flatMap(([field, change]) => {
    if (!isRecord(change)) return [];
    const name = fieldName(field, section);
    const [added, removed] = [words(change.added), words(change.removed)];
    if (added.length + removed.length > 0) {
      return [
        ...(added.length > 0 ? [`${name}: ${t("settings.audit.added", { words: list(added) })}`] : []),
        ...(removed.length > 0 ? [`${name}: ${t("settings.audit.removed", { words: list(removed) })}`] : []),
      ];
    }
    const [from, to] = [shortValue(field, change.from), shortValue(field, change.to)];
    return [
      from !== null && to !== null
        ? t("settings.audit.from_to", { name, from, to })
        : t("settings.audit.changed_field", { name }),
    ];
  });
}

const sectionName = (section: string | null): string => {
  const key = `settings.audit.section.${section ?? ""}`;
  return hasMessage(key) ? t(key) : (section ?? "");
};

/** Everything that `describeAudit` has a sentence for; codes.test.ts compares it with the backend. */
export const isKnownAction = (action: string): boolean => hasMessage(`settings.audit.${action}`);

export function describeAudit({ action, detail, object_id: objectId }: AuditEntry): AuditLine {
  const plain = (name: MessageKey, params: Record<string, string> = {}) => t(name, params);
  const key = `settings.audit.${action}`;
  const line = (sentence: string, details: string[] = []): AuditLine => ({
    text: sentence,
    details,
    isWarning: action === "login_failed" || action === "import_failed",
  });
  switch (action) {
    case "login":
      return line(plain(detail.via === "telegram" ? "settings.audit.login_telegram" : "settings.audit.login"));
    case "user_created": {
      const role = `role.${text(detail.role)}`;
      return line(
        plain("settings.audit.user_created", {
          login: text(detail.login),
          role: hasMessage(role) ? t(role).toLowerCase() : text(detail.role),
        }),
      );
    }
    case "user_updated": {
      const what = words(detail.changed).map((name) => {
        const changed = `settings.audit.changed.${name}`;
        return hasMessage(changed) ? t(changed) : name;
      });
      return line(plain("settings.audit.user_updated", { login: text(detail.login), what: what.join(", ") }));
    }
    case "import_uploaded":
    case "report_created":
    case "report_downloaded":
    case "report_deleted":
      return line(plain(`settings.audit.${action}`, { file_name: text(detail.file_name) }));
    case "import_kind_chosen":
    case "import_mapped":
      return line(plain(`settings.audit.${action}`, { kind: kindName(detail.kind) }));
    case "import_done":
      return line(
        plain("settings.audit.import_done", {
          kind: kindName(detail.kind),
          new: formatNumber(Number(detail.new)),
          updated: formatNumber(Number(detail.updated)),
          error: formatNumber(Number(detail.error)),
        }),
      );
    case "import_failed":
      return line(plain("settings.audit.import_failed", { reason: errorText(new ApiError(0, text(detail.code))) }));
    case "settings_updated":
      return line(plain("settings.audit.settings_updated", { section: sectionName(objectId) }), changeLines(detail.changes, objectId));
  }
  if (hasMessage(key)) return line(t(key, { name: text(detail.name) }), changeLines(detail.changes));
  return line(plain("settings.audit.other", { action }));
}
