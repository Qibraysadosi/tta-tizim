import { hasMessage, t } from "@/i18n";

export type ErrorParams = Readonly<Record<string, unknown>>;

/**
 * A failed API call. `code` comes from the server. With status 0 no whole answer arrived: "network" when the connection
 * broke, "timeout" when the server stayed silent.
 */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly params: ErrorParams = {},
  ) {
    super(`${status} ${code}`);
    this.name = "ApiError";
  }
}

const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null;

/** Used when the body has no code of ours: a proxy page, a framework error, an empty answer. */
function codeForStatus(status: number): string {
  if (status === 403) return "forbidden";
  if (status === 404) return "not_found";
  if (status === 422) return "validation_error";
  return status >= 500 ? "server" : "unknown";
}

/** Reads `{"detail": {"code", "params"}}`; any other body falls back to a code chosen by the HTTP status. */
export function parseError(status: number, body: string): ApiError {
  let detail: unknown;
  try {
    const json: unknown = JSON.parse(body);
    detail = isRecord(json) ? json.detail : undefined;
  } catch {
    detail = undefined;
  }
  if (isRecord(detail) && typeof detail.code === "string") {
    return new ApiError(status, detail.code, isRecord(detail.params) ? detail.params : {});
  }
  return new ApiError(status, codeForStatus(status));
}

/** Text for the user: by error code, else by status, else a general one. */
export function errorText(error: unknown): string {
  if (!(error instanceof ApiError)) return t("error.unknown");
  const shown = Object.fromEntries(
    Object.entries(error.params).filter(
      (entry): entry is [string, string | number] => typeof entry[1] === "string" || typeof entry[1] === "number",
    ),
  );
  const key = [error.code, codeForStatus(error.status)].map((code) => `error.${code}`).find(hasMessage);
  return t(key ?? "error.unknown", shown);
}
