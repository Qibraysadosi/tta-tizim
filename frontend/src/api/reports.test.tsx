import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { Toaster } from "@/components/ui/Toaster";
import { NO_IDS } from "@/lib/filters";
import { dismissToast, getToasts } from "@/lib/toast";
import { renderApp } from "@/test-utils";
import { filterOrder, type Report, type ReportOrder, useCreateReport, useDeleteReport, useReports } from "./reports";

const report: Report = {
  id: 12,
  kind: "daily_pdf",
  file_name: "Kunlik xulosa 21.12.2026.pdf",
  file_size: 21_967,
  first_day: "2026-12-21",
  last_day: "2026-12-21",
  params: { day: "2026-12-21" },
  created_at: "2026-12-22T04:41:00Z",
  created_by: { id: 1, full_name: "Namunaev Botir" },
};
const order: ReportOrder = { kind: "daily_pdf", day: "2026-12-21" };
const refusal = (status: number, code: string, params = {}) => Response.json({ detail: { code, params } }, { status });

/** Answers by call; the list always has the documents of `list`. */
let answers: Record<string, () => Response>;
let list: Report[];
let calls: string[];
let saved: string[];

beforeEach(() => {
  [answers, list, calls, saved] = [{}, [], [], []];
  vi.stubGlobal("fetch", (path: string, { method = "GET" }: RequestInit) => {
    const call = `${method} ${path.split("?")[0] ?? ""}`;
    calls.push(call);
    if (call === "GET /api/reports") {
      return Promise.resolve(Response.json({ items: list, total: list.length, page: 1, page_size: 10 }));
    }
    const answer = answers[call];
    return Promise.resolve(answer ? answer() : refusal(404, "not_found"));
  });
  URL.createObjectURL = () => "blob:report";
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
    saved.push(this.download);
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
  for (const { id } of getToasts()) dismissToast(id);
});

function Desk() {
  const list = useReports(1, 10);
  const creation = useCreateReport();
  const removal = useDeleteReport();
  return (
    <>
      <p>{list.data?.items.map(({ file_name }) => file_name).join() || "bo'sh"}</p>
      <button onClick={() => creation.mutate(order)}>Tuzish</button>
      <button onClick={() => removal.mutate(report)}>O'chirish</button>
      <Toaster />
    </>
  );
}

async function press(name: string) {
  renderApp(<Desk />);
  expect(await screen.findByText("bo'sh")).toBeInTheDocument();
  calls = [];
  await userEvent.click(screen.getByRole("button", { name }));
}

describe("one tap", () => {
  test("makes the document, saves it under its own name and adds it to the list", async () => {
    answers["POST /api/reports"] = () => {
      list = [report];
      return Response.json(report, { status: 201 });
    };
    answers["GET /api/reports/12/file"] = () => new Response("%PDF-1.4");
    await press("Tuzish");
    expect(await screen.findByText("Yuklab olindi: Kunlik xulosa 21.12.2026.pdf")).toBeInTheDocument();
    expect(saved).toEqual(["Kunlik xulosa 21.12.2026.pdf"]);
    await waitFor(() => expect(screen.getByRole("paragraph")).toHaveTextContent("Kunlik xulosa 21.12.2026.pdf"));
    expect(calls).toEqual(["POST /api/reports", "GET /api/reports/12/file", "GET /api/reports"]);
  });

  test("a refusal is explained, and nothing is saved", async () => {
    answers["POST /api/reports"] = () => refusal(422, "report_too_large", { max_rows: 50_000 });
    await press("Tuzish");
    expect(await screen.findByText(/^Jadval juda katta: ko'pi bilan 50\s000 qator\./)).toBeInTheDocument();
    expect(saved).toEqual([]);
  });

  test("when only the download fails, the message says where the document waits", async () => {
    answers["POST /api/reports"] = () => Response.json(report, { status: 201 });
    answers["GET /api/reports/12/file"] = () => refusal(404, "report_file_missing");
    await press("Tuzish");
    expect(await screen.findByText(/^Fayl tayyor, lekin yuklab olinmadi\. Uni «Hisobotlar» sahifasidan oling\.$/)).toBeInTheDocument();
    expect(getToasts().map(({ tone }) => tone)).toEqual(["error"]);
  });
});

test("the list is read again after a deletion, also after a failed one: somebody else may have been quicker", async () => {
  answers["DELETE /api/reports/12"] = () => refusal(404, "report_not_found");
  await press("O'chirish");
  expect(await screen.findByText("Hisobot topilmadi: u o'chirilgan bo'lishi mumkin.")).toBeInTheDocument();
  await waitFor(() => expect(calls).toEqual(["DELETE /api/reports/12", "GET /api/reports"]));

  answers["DELETE /api/reports/12"] = () => new Response(null, { status: 204 });
  await userEvent.click(screen.getByRole("button", { name: "O'chirish" }));
  expect(await screen.findByText("Hisobot o'chirildi.")).toBeInTheDocument();
});

test("an order has the filters that the page shows, and no others that are still in the address", () => {
  const ids = { ...NO_IDS, course: [3], operator: [5] };
  expect(filterOrder({ period: "custom", from: "2026-12-01", to: "2026-12-22", ids }, ["course", "district"])).toEqual({
    from: "2026-12-01",
    to: "2026-12-22",
    course_id: [3],
    district_id: [],
    source_id: [],
    operator_id: [],
  });
});
