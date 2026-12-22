import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, test, vi } from "vitest";
import { api, uploadForm } from "@/api/client";
import { ApiError } from "@/api/errors";
import ImportPage from "@/pages/ImportPage";
import { renderApp } from "@/test-utils";
import type { BatchDetail, Preview } from "./api";
import BatchPage from "./BatchPage";

vi.mock("@/api/client", async (original) => ({ ...(await original<object>()), uploadForm: vi.fn() }));

const batch: BatchDetail = {
  id: 7,
  kind: "voucher",
  status: "done",
  file_name: "vaucherlar.xlsx",
  file_size: 11_000,
  uploaded_by: { id: 1, full_name: "Namunaev Botir" },
  created_at: "2025-12-20T05:00:00Z",
  started_at: "2025-12-20T05:00:01Z",
  finished_at: "2025-12-20T05:00:05Z",
  rows_total: 63,
  rows_new: 60,
  rows_updated: 1,
  rows_skipped: 0,
  rows_error: 2,
  summary: { ours: 50, sheets: ["Ro'yxat"] },
  errors: [
    { row: 6, code: "no_name", column: "name", params: { sheet: "Ro'yxat" } },
    { row: 7, code: "no_name", column: "name", params: { sheet: "Ro'yxat" } },
  ],
};

const preview: Preview = {
  kind: "voucher",
  headers: [
    { key: "kim", title: "Kim", samples: ["Karimova Dilnoza"] },
    { key: "raqam", title: "Raqam", samples: ["+998 00 111 22 33"] },
  ],
  fields: [
    { name: "name", required: true, kind: "text", shared: false, suggested: null },
    { name: "phone", required: false, kind: "phone", shared: false, suggested: "raqam" },
  ],
  value_fields: [],
  options: { full_snapshot: true },
  saved_mapping: false,
};

const answers = new Map<string, unknown>();
beforeEach(() => {
  answers.clear();
  sessionStorage.clear();
  vi.spyOn(api, "get").mockImplementation((path) =>
    answers.has(path) ? Promise.resolve(answers.get(path) as never) : Promise.reject(new ApiError(404, "import_not_found")),
  );
});

const openBatch = (some: Partial<BatchDetail>, address = "/import/7") => {
  answers.set("/api/imports/7", { ...batch, ...some });
  return renderApp(
    <Routes>
      <Route path="/import/:id" element={<BatchPage />} />
      <Route path="*" element={<p>boshqa sahifa</p>} />
    </Routes>,
    { at: address, role: "admin" },
  );
};

describe("one import", () => {
  test("tells the result in words and which rows were not taken", async () => {
    openBatch({});
    expect(await screen.findByRole("heading", { name: "Vaucher ro'yxati yangilandi" })).toBeInTheDocument();
    expect(screen.getByText("50 tasi bizning fuqarolar.")).toBeInTheDocument();
    expect(screen.getByText("Ism yo'q yoki uni o'qib bo'lmaydi")).toBeInTheDocument();
    expect(screen.getByText(/6–7/)).toBeInTheDocument();
    expect(screen.getByText("olinmadi")).toBeInTheDocument();
    expect(screen.queryByText("Aynan shu fayl avval yuklangan")).toBeNull();
  });

  test("while it runs the page may be closed, and the result comes by itself", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    openBatch({ status: "running", finished_at: null, summary: {}, errors: [] });
    expect(await screen.findByRole("heading", { name: "Fayl ishlanmoqda" })).toBeInTheDocument();
    expect(screen.getByText(/Sahifani yopsangiz ham to'xtamaydi/)).toBeInTheDocument();
    answers.set("/api/imports/7", batch);
    await act(() => vi.advanceTimersByTimeAsync(2_100));
    expect(await screen.findByRole("heading", { name: "Vaucher ro'yxati yangilandi" })).toBeInTheDocument();
  });

  test("a file that failed says why, what to do, and that nothing was changed", async () => {
    openBatch({ status: "failed", kind: null, summary: { code: "file_has_password", params: {} }, errors: [] });
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Faylga parol qo'yilgan.");
    expect(alert).toHaveTextContent("Bazadagi ma'lumot o'zgarmadi.");
    expect(screen.getByRole("link", { name: "Boshqa fayl yuklash" })).toHaveAttribute("href", "/import");
  });

  test("the same file once more shows the old result and offers to take it all the same", async () => {
    openBatch({}, "/import/7?duplicate=1");
    expect(await screen.findByText("Aynan shu fayl avval yuklangan")).toBeInTheDocument();
    const note = screen.getByRole("status");
    expect(within(note).getByText("Baribir qayta yuklash")).toBeInTheDocument();
    expect(within(note).getByText("Ustunlarni qayta moslash")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Vaucher ro'yxati yangilandi" })).toBeInTheDocument();
  });

  test("an address without an import leads back to the list", async () => {
    openBatch({}, "/import/99");
    expect(await screen.findByText("Bunday import topilmadi")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Import" })).toHaveAttribute("href", "/import");
  });
});

describe("questions about a file", () => {
  test("a list that lacks many people: the careful answer is chosen already", async () => {
    const user = userEvent.setup();
    const saved = { ...preview, saved_mapping: true, fields: preview.fields.map((field) => ({ ...field, suggested: field.suggested ?? "kim" })) };
    answers.set("/api/imports/7/preview", saved);
    const post = vi.spyOn(api, "post").mockResolvedValue({ ...batch, status: "running", summary: {} });
    openBatch({ status: "needs_mapping", summary: { code: "looks_partial", params: { missing: 1440, stored: 1500 } } });
    expect(await screen.findByText(/^Bazadagi 1.500 kishidan 1.440 tasi bu faylda yo'q\.$/)).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Yo'q, faqat bir qismi" })).toBeChecked();
    await user.click(screen.getByRole("button", { name: "Importni boshlash" }));
    expect(post).toHaveBeenCalledWith("/api/imports/7/mapping", {
      columns: { name: "kim", phone: "raqam" },
      values: {},
      options: { full_snapshot: false },
    });
  });

  test("the wizard marks what is missing after an attempt, not on arrival at a step", async () => {
    const user = userEvent.setup();
    answers.set("/api/imports/7/preview", preview);
    const post = vi.spyOn(api, "post").mockResolvedValue({ ...batch, status: "running", summary: {} });
    openBatch({ status: "needs_mapping", summary: {}, errors: [] });
    const name = await screen.findByRole("combobox", { name: "F.I.Sh. yoki ismi (majburiy)" });
    expect(screen.queryByRole("alert")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Keyingisi" }));
    expect(screen.getByText("Bu ustunsiz fayl yuklanmaydi. Ustunni tanlang.")).toBeInTheDocument();
    await user.selectOptions(name, "Kim");
    await user.click(screen.getByRole("button", { name: "Keyingisi" }));

    expect(await screen.findByRole("heading", { name: "Oxirgi savol" })).toBeInTheDocument();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByText(/^Bittasini tanlang/)).toBeNull();
    await user.click(screen.getByRole("button", { name: "Importni boshlash" }));
    expect(screen.getByText(/^Bittasini tanlang/)).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
    await user.click(screen.getByRole("radio", { name: "Ha, to'liq ro'yxat" }));
    await user.click(screen.getByRole("button", { name: "Importni boshlash" }));
    expect(post).toHaveBeenCalledWith("/api/imports/7/mapping", {
      columns: { name: "kim", phone: "raqam" },
      values: {},
      options: { full_snapshot: true },
    });
  });
});

describe("the list", () => {
  const meta = (freshness: unknown[]) => ({ freshness });
  const history = (items: unknown[]) => ({ items, total: items.length, page: 1, page_size: 20 });
  const open = () =>
    renderApp(
      <Routes>
        <Route path="/import" element={<ImportPage />} />
        <Route path="/import/:id" element={<p>bitta import</p>} />
      </Routes>,
      { at: "/import", role: "admin" },
    );

  test("an empty panel says where to begin", async () => {
    answers.set("/api/imports?page=1&page_size=20", history([]));
    answers.set("/api/meta", meta([{ kind: "telegram", last_import_at: null, is_stale: true, limit_days: 2 }]));
    open();
    expect(await screen.findByText("Hali bitta ham fayl yuklanmagan")).toBeInTheDocument();
    expect(await screen.findByText("hali yuklanmagan")).toBeInTheDocument();
    expect(screen.queryByText("Javobingizni kutyapti")).toBeNull();
  });

  test("files that wait for an answer stand above the history", async () => {
    answers.set("/api/meta", meta([]));
    answers.set("/api/imports?page=1&page_size=20", history([{ ...batch, status: "needs_mapping", summary: {} }]));
    open();
    expect(await screen.findByText("Javobingizni kutyapti")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Davom etish/ })).toHaveAttribute("href", "/import/7");
  });

  test("a chosen file is sent and opens its own page; a refused one can be tried again", async () => {
    answers.set("/api/meta", meta([]));
    answers.set("/api/imports?page=1&page_size=20", history([]));
    const send = vi.mocked(uploadForm);
    send.mockRejectedValueOnce(new ApiError(413, "file_too_large", { max_mb: 50 }));
    send.mockResolvedValueOnce({ ...batch, duplicate: false });
    const user = userEvent.setup();
    const { router } = open();
    const input = document.querySelector<HTMLInputElement>('input[type="file"]');
    if (!input) throw new Error("no field for a file");
    await user.upload(input, new File(["a;b"], "katta.csv", { type: "text/csv" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("«katta.csv» yuklanmadi");
    expect(alert).toHaveTextContent("50 MB");
    await user.click(screen.getByRole("button", { name: "Qayta urinish" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/import/7"));
    expect(send).toHaveBeenCalledTimes(2);
  });
});
