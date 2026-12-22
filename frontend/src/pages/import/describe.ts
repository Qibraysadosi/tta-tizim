import { hasMessage, t } from "@/i18n";
import type { Batch } from "./api";

/** The name of the source that a file is about, as everywhere in the panel. */
export const nameOfKind = ({ kind }: Pick<Batch, "kind">) => (kind ? t(`source.${kind}`) : t("import.kind.unknown"));

/** "Tuman yoki shahar" for the field `district` of a voucher list; a field that this panel does not know keeps its name. */
export function fieldName(kind: string, name: string): string {
  const key = `import.field.${kind}.${name}`;
  return hasMessage(key) ? t(key) : name;
}

/** The state of a person in the voucher system, in the words of the matching page: "Ariza bergan", "O'qiyapti". */
export function statusName(code: string): string {
  const key = `match.status.${code}`;
  return hasMessage(key) ? t(key) : code;
}
