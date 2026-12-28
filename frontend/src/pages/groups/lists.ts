/**
 * The lists of the page and their addresses. The parameters are those of the API, so a link from the home page
 * says what it means: `/guruhlar?mark=not_admitted`, `/guruhlar?mark=pace`, `/guruhlar?progress=finished`.
 */
import { pageNumber, type ParamPatch, patchParams } from "@/hooks/usePageParams";

export const LISTS = ["active", "finished", "unknown", "not_admitted", "at_risk"] as const;
export type List = (typeof LISTS)[number];
export type ProblemListName = Extract<List, "not_admitted" | "at_risk">;
/** Lists of groups; the names are those of the API. In `unknown` are the groups without any attendance. */
export type Progress = Exclude<List, ProblemListName>;

export const isOfGroups = (list: List): list is Progress => list !== "not_admitted" && list !== "at_risk";

/** The two ways to be at risk: hopeless, and only if nothing changes. */
export const RISKS = ["impossible", "pace"] as const;
export type Risk = (typeof RISKS)[number];

/** The most that the API gives at once: a list that is read from the top down should hardly ever have a second page. */
const PAGE_SIZE = 200;

export function readList(params: URLSearchParams): List {
  const marks = params.getAll("mark");
  if (marks.includes("not_admitted")) return "not_admitted";
  if (RISKS.some((risk) => marks.includes(risk))) return "at_risk";
  const progress = params.get("progress");
  return progress === "finished" || progress === "unknown" ? progress : "active";
}

/** Marks to ask the API for; none for a list of groups. */
export function readMarks(params: URLSearchParams): string[] {
  const list = readList(params);
  if (list === "not_admitted") return ["not_admitted"];
  return list === "at_risk" ? RISKS.filter((risk) => params.getAll("mark").includes(risk)) : [];
}

export function listParams(list: List): ParamPatch {
  return {
    progress: isOfGroups(list) && list !== "active" ? list : null,
    mark: list === "not_admitted" ? "not_admitted" : list === "at_risk" ? RISKS : null,
  };
}

function apiPath(path: string, courses: readonly number[], own: ParamPatch, page: number, pageSize: number): string {
  const query = patchParams(new URLSearchParams(), {
    course_id: courses.map(String),
    ...own,
    page: String(page),
    page_size: String(pageSize),
  });
  return `${path}?${query.toString()}`;
}

/** The open list. How long the others are comes with every answer, so beside the students one group is enough. */
export function groupsPath(courses: readonly number[], params: URLSearchParams): string {
  const list = readList(params);
  if (!isOfGroups(list)) return apiPath("/api/groups", courses, {}, 1, 1);
  return apiPath("/api/groups", courses, { progress: list }, pageNumber(params), PAGE_SIZE);
}

/** Students with a problem. The numbers of all marks come with every answer, so for them one row is enough. */
export function examPath(
  courses: readonly number[],
  params: URLSearchParams,
  { isNumbersOnly = false }: { isNumbersOnly?: boolean } = {},
): string {
  const all_groups = params.has("all_groups") ? "true" : null;
  if (isNumbersOnly) return apiPath("/api/groups/exam", courses, { all_groups }, 1, 1);
  return apiPath("/api/groups/exam", courses, { mark: readMarks(params), all_groups }, pageNumber(params), PAGE_SIZE);
}
