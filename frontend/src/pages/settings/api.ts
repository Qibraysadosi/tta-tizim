/** Settings, dictionaries and accounts as the sub-pages of «Sozlamalar» see them. */
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ApiError, errorText } from "@/api/errors";
import { useApiQuery } from "@/api/query";
import type { Schema } from "@/api/types";
import { t } from "@/i18n";
import { showToast } from "@/lib/toast";

export type AppSettings = Required<Schema<"AppSettings">>;
export type SectionName = keyof AppSettings;
export type Course = Schema<"CourseOut">;
export type District = Schema<"DistrictOut">;
export type Operator = Schema<"OperatorOut">;
export type Organization = Schema<"OrganizationOut">;
export type Account = Schema<"UserOut">;
export type Recalculation = Schema<"Recalculation">;
export type UnknownText = Schema<"UnrecognizedText">;
export type Unrecognized = Schema<"Unrecognized">;

export const SETTINGS = "/api/settings";
export const COURSES = `${SETTINGS}/courses`;
export const DISTRICTS = `${SETTINGS}/districts`;
export const OPERATORS = `${SETTINGS}/operators`;
export const ORGANIZATIONS = `${SETTINGS}/organizations`;
export const RECALCULATION = `${SETTINGS}/recalculation`;
export const USERS = "/api/users";

/** The server answers with every section filled in; the generated type cannot know that. */
export const useSettings = () => useApiQuery<AppSettings>(SETTINGS);
export const useCourses = () => useApiQuery<Course[]>(COURSES);
export const useDistricts = () => useApiQuery<District[]>(DISTRICTS);
export const useOperators = (enabled = true) => useApiQuery<Operator[]>(OPERATORS, { enabled });
export const useUnrecognized = (limit: number) =>
  useApiQuery<Unrecognized>(`${SETTINGS}/unrecognized?limit=${limit}`, { staleTime: 10_000 });

/**
 * A change on one of these pages. Everything that was loaded before is out of date with it: names stand in the filters of
 * every page, the signers in the attendance sheet. What is on the screen is read again before the change counts as
 * finished, so a window closes over a list that is up to date; the other pages are read again when they are opened.
 */
export function useChange<Body, Answer>(
  send: (body: Body) => Promise<Answer>,
  { done, onSaved }: { done?: (answer: Answer, body: Body) => string; onSaved?: (answer: Answer) => void } = {},
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: send,
    onSuccess: async (answer, body) => {
      await queryClient.invalidateQueries();
      if (done) showToast(done(answer, body));
      onSaved?.(answer);
    },
    onError: (error) => {
      // The list on the screen is out of date: somebody else has changed it meanwhile.
      if (error instanceof ApiError && (error.status === 404 || error.status === 409)) void queryClient.invalidateQueries();
    },
  });
}

/** Fields that differ from the stored ones: whatever somebody else has changed in the others meanwhile stays. */
export const changedOf = <Draft extends object>(now: Draft, before: Draft): Partial<Draft> =>
  Object.fromEntries(
    Object.entries(now).filter(([name, value]) => JSON.stringify(value) !== JSON.stringify(before[name as keyof Draft])),
  ) as Partial<Draft>;

/** The text of a refusal. Two codes say more when their parameters are read, too. */
export function refusalText(error: unknown): string {
  if (error instanceof ApiError) {
    const { spelling, name, is_active: isActive } = error.params;
    if (error.code === "spelling_taken" && isActive === false && typeof name === "string") {
      return t("settings.spelling_taken_off", { spelling: String(spelling), name });
    }
    if ((error.code === "telegram_id_taken" || error.code === "telegram_username_taken") && typeof name === "string") {
      return t("settings.telegram_taken", { name });
    }
  }
  return errorText(error);
}

/** Is it the name or one of the other spellings that the server refused? */
export const isAbout = (error: unknown, text: string): boolean =>
  error instanceof ApiError &&
  typeof error.params.spelling === "string" &&
  error.params.spelling.trim().toLowerCase() === text.trim().toLowerCase();
