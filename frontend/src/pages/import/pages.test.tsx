import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { api, uploadForm } from "@/api/client";
import { ApiError } from "@/api/errors";
import { StaleBanner } from "@/components/ui/StaleBanner";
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
afterEach(() => vi.useRealTimers());
beforeEach(() => {
  answers.clear();
  sessionStorage.clear();
  vi.spyOn(api, "get").mockImplementation((path) =>
    answers.has(path) ? Promise.resolve(answers.get(path) as never) : Promise.reject(new ApiError(404, "import_not_found")),
  );
});

const meta = (freshness: unknown[]) => ({ freshness });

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
    expect(screen.getByText("50 kishi bizning markazga yozilgan.")).toBeInTheDocument();
    expect(screen.getByText("Ism yo'q yoki uni o'qib bo'lmaydi")).toBeInTheDocument();
    expect(screen.getByText(/6–7/)).toBeInTheDocument();
    expect(screen.getByText("olinmadi")).toBeInTheDocument();
    expect(screen.queryByText("Aynan shu fayl avval yuklangan")).toBeNull();
  });

  test("a channel without its discussion group is half of the leads: the result says which file is missing", async () => {
    const channel = { kind: "telegram" as const, summary: { leads: { new: 60, updated: 0 } }, errors: [] };
    const missing = /^Operatorlar ishi hali yuklanmagan: reaksiya va izohlar muhokama guruhida turadi\./;
    answers.set("/api/meta", { ...meta([]), first_day: "2025-07-01", has_work: false });
    const { unmount } = openBatch(channel);
    expect(await screen.findByText(missing)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Qanday eksport qilinadi" })).toHaveAttribute("href", "/import");
    unmount();

    answers.set("/api/meta", { ...meta([]), first_day: "2025-07-01", has_work: true });
    openBatch(channel);
    expect(await screen.findByText("Lidlar: 60 ta yangi.")).toBeInTheDocument();
    expect(screen.queryByText(missing)).not.toBeInTheDocument();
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

  const chooseFile = async (user: ReturnType<typeof userEvent.setup>, name = "vaucherlar.xlsx") => {
    const input = document.querySelector<HTMLInputElement>('input[type="file"]');
    if (!input) throw new Error("no field for a file");
    await user.upload(input, new File(["PK"], name));
  };

  test("this very file, sent once more from its own page, shows the result and not an endless wait", async () => {
    vi.mocked(uploadForm).mockReset().mockResolvedValue({ ...batch, duplicate: true });
    const user = userEvent.setup();
    openBatch({});
    await screen.findByRole("heading", { name: "Vaucher ro'yxati yangilandi" });
    await chooseFile(user);
    expect(await screen.findByText("Aynan shu fayl avval yuklangan")).toBeInTheDocument();
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

  test("choosing the columns again names the kind, and another attempt still asks for the same", async () => {
    const send = vi.mocked(uploadForm).mockReset().mockRejectedValueOnce(new ApiError(0, "network"));
    send.mockResolvedValueOnce({ ...batch, id: 10, duplicate: false });
    answers.set("/api/imports/9", { ...batch, id: 9 });
    const user = userEvent.setup();
    openBatch({}, "/import/9");
    await screen.findByText("Shu faylni qayta tanlash");
    await chooseFile(user);
    await user.click(await screen.findByRole("button", { name: "Qayta urinish" }));
    await waitFor(() => expect(send).toHaveBeenCalledTimes(2));
    for (const [, form] of send.mock.calls) {
      expect([form.get("remap"), form.get("kind"), form.get("force")]).toEqual(["true", "voucher", null]);
    }
  });

  test("«yangilandi» is said only when something was changed", async () => {
    const { unmount } = openBatch({ rows_new: 0, rows_updated: 0, rows_skipped: 2, rows_error: 19 });
    expect(await screen.findByRole("heading", { name: "Yangi narsa topilmadi" })).toBeInTheDocument();
    expect(screen.getByText(/Bazaga hech narsa qo'shilmadi/)).toBeInTheDocument();
    unmount();
    // Nobody new, but five people are not counted any more.
    openBatch({ rows_new: 0, rows_updated: 0, rows_skipped: 58, rows_error: 0, summary: { ours: 50, left_out: 5 }, errors: [] });
    expect(await screen.findByRole("heading", { name: "Vaucher ro'yxati yangilandi" })).toBeInTheDocument();
  });

  test("a list that was read as a part says so, and the button beside it leads to that question", async () => {
    const send = vi.mocked(uploadForm).mockReset().mockResolvedValue({ ...batch, id: 11, status: "needs_mapping", duplicate: false });
    answers.set("/api/imports/12", { ...batch, id: 12, summary: { ours: 50, is_part: true, left_out: 0, not_in_file: 5 } });
    answers.set("/api/imports/11", { ...batch, id: 11, status: "needs_mapping", summary: {} });
    const user = userEvent.setup();
    const { router } = openBatch({}, "/import/12");
    const card = (await screen.findByRole("heading", { name: "Bu to'liq ro'yxat edimi?" })).closest("section");
    if (!card) throw new Error("the heading stands in no card");
    expect(card).toHaveTextContent(/^Bu to'liq ro'yxat edimi\?Bazadagi 5 kishi bu faylda yo'q, lekin hisobda qoldi\./);
    const input = within(card).getByLabelText<HTMLInputElement>("Faylni tanlab, javobni o'zgartirish");
    await user.upload(input, new File(["PK"], "vaucherlar.xlsx"));
    await waitFor(() => expect(router.state.location.search).toBe("?step=questions"));
    expect(send.mock.calls[0]?.[1].get("remap")).toBe("true");
  });

  test("a whole list that let people go can be called a part; with nobody gone there is nothing to ask", async () => {
    const { unmount } = openBatch({ summary: { ours: 50, is_part: false, left_out: 5, not_in_file: 5 } });
    expect(await screen.findByRole("heading", { name: "Bu ro'yxatning bir qismi edimi?" })).toBeInTheDocument();
    unmount();
    const { unmount: close } = openBatch({ summary: { ours: 50, is_part: false, left_out: 0, not_in_file: 0 } });
    expect(await screen.findByText("Fayl to'liq ro'yxat deb o'qildi.")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: /edimi\?$/ })).toBeNull();
    close();
    // Attendance is asked about its days, not about people.
    openBatch({ kind: "attendance", summary: { groups: 2, is_part: true } });
    expect(await screen.findByRole("heading", { name: "Faylda shu oylarning hamma darslari bormidi?" })).toBeInTheDocument();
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

  test("whoever looks the columns through at the second question sends the columns that they have chosen there", async () => {
    const user = userEvent.setup();
    const saved = { ...preview, saved_mapping: true, fields: preview.fields.map((field) => ({ ...field, suggested: field.suggested ?? "kim" })) };
    answers.set("/api/imports/7/preview", saved);
    const post = vi.spyOn(api, "post").mockResolvedValue({ ...batch, status: "running", summary: {} });
    openBatch({ status: "needs_mapping", summary: { code: "looks_partial", params: { missing: 1440, stored: 1500 } } });
    await user.click(await screen.findByRole("button", { name: "Ustunlarni ko'rib chiqish" }));
    await user.selectOptions(await screen.findByRole("combobox", { name: /^Telefon/ }), "");
    await user.click(screen.getByRole("button", { name: "Keyingisi" }));
    await user.click(await screen.findByRole("radio", { name: "Yo'q, faqat bir qismi" }));
    await user.click(screen.getByRole("button", { name: "Importni boshlash" }));
    expect(post).toHaveBeenCalledWith("/api/imports/7/mapping", {
      columns: { name: "kim" },
      values: {},
      options: { full_snapshot: false },
    });
  });

  test("after the last answer «back» leaves the import: the questions are not asked once more on the way", async () => {
    const user = userEvent.setup();
    answers.set("/api/imports/7/preview", { ...preview, fields: preview.fields.map((field) => ({ ...field, suggested: "kim", shared: true })) });
    answers.set("/api/imports/7", { ...batch, status: "needs_mapping", summary: {}, errors: [] });
    vi.spyOn(api, "post").mockResolvedValue({ ...batch, status: "running", summary: {} });
    const { router } = renderApp(
      <Routes>
        <Route path="/import/:id" element={<BatchPage />} />
        <Route path="*" element={<p>boshqa sahifa</p>} />
      </Routes>,
      { at: "/import", role: "admin" },
    );
    await act(() => router.navigate("/import/7"));
    await user.click(await screen.findByRole("button", { name: "Keyingisi" }));
    expect(router.state.location.search).toBe("?step=questions");
    await user.click(await screen.findByRole("radio", { name: "Ha, to'liq ro'yxat" }));
    await user.click(screen.getByRole("button", { name: "Importni boshlash" }));
    expect(await screen.findByRole("heading", { name: "Fayl ishlanmoqda" })).toBeInTheDocument();
    await waitFor(() => expect(router.state.location.search).toBe(""));
    await act(() => router.navigate(-1));
    expect(screen.getByText("boshqa sahifa")).toBeInTheDocument();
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
  const history = (items: unknown[], total = items.length) => ({ items, total, page: 1, page_size: 20 });
  const UNFINISHED = "/api/imports?status=uploaded&status=needs_mapping&status=running&page_size=100";
  const open = (at = "/import") =>
    renderApp(
      <Routes>
        <Route path="/import" element={<ImportPage />} />
        <Route path="/import/:id" element={<p>bitta import</p>} />
      </Routes>,
      { at, role: "admin" },
    );
  const chooseFile = async (user: ReturnType<typeof userEvent.setup>, name: string, input = document.querySelector("input")) => {
    if (!input) throw new Error("no field for a file");
    await user.upload(input, new File(["a;b"], name, { type: "text/csv" }));
  };

  test("an empty panel says where to begin", async () => {
    answers.set("/api/imports?page=1&page_size=20", history([]));
    answers.set("/api/meta", meta([{ kind: "telegram", last_import_at: null, is_stale: true, limit_days: 2 }]));
    open();
    expect(await screen.findByText("Hali bitta ham fayl yuklanmagan")).toBeInTheDocument();
    expect(await screen.findByText("hali yuklanmagan")).toBeInTheDocument();
    expect(screen.queryByText("Javobingizni kutyapti")).toBeNull();
  });

  test("files that wait for an answer stand above the history, and running ones apart from them", async () => {
    answers.set("/api/meta", meta([]));
    // They are asked for by themselves: twenty newer imports may stand before them in the history.
    answers.set("/api/imports?page=1&page_size=20", history([batch]));
    const running = { ...batch, id: 8, file_name: "davomat.xlsx", status: "running", summary: {} };
    answers.set(UNFINISHED, history([running, { ...batch, status: "needs_mapping", summary: {} }]));
    const { unmount } = open();
    const cardOf = (title: string) => screen.getByRole("heading", { name: title }).closest("section");
    expect(await screen.findByRole("heading", { name: "Javobingizni kutyapti" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Davom etish/ })).toHaveAttribute("href", "/import/7");
    expect(cardOf("Javobingizni kutyapti")).not.toHaveTextContent("davomat.xlsx");
    expect(cardOf("Hozir ishlanmoqda")).toHaveTextContent("davomat.xlsx");
    unmount();

    answers.set(UNFINISHED, history([running]));
    open();
    expect(await screen.findByRole("heading", { name: "Hozir ishlanmoqda" })).toBeInTheDocument();
    expect(screen.queryByText("Javobingizni kutyapti")).toBeNull();
  });

  test("a source is as old as the last day inside its file", async () => {
    vi.setSystemTime(new Date("2026-12-29T06:00:00Z"));
    const uploaded = { last_import_at: "2026-12-29T05:00:00Z", limit_days: 7 };
    const sources = [
      { ...uploaded, kind: "telegram", limit_days: 2, is_stale: true, data_until: "2026-12-20", as_of: "2026-12-20" },
      { ...uploaded, kind: "sheet", is_stale: false, data_until: null, as_of: "2026-12-29" },
      { ...uploaded, kind: "voucher", is_stale: false, data_until: "2026-12-26", as_of: "2026-12-29" },
    ];
    answers.set("/api/imports?page=1&page_size=20", history([]));
    answers.set("/api/meta", meta(sources));
    open();
    const row = async (name: RegExp) => (await screen.findByRole("button", { name })).textContent;
    expect(await row(/^Lidlar \(Telegram\)/)).toMatch(/9 kundan beri yangilanmaganyuklangan 29-dekabr, ma'lumot 20-dekabrgacha/);
    expect(await row(/^«Kursga yozilganlar»/)).toMatch(/yuklangan 29-dekabrhar 7 kunda yangilang$/);
    expect(await row(/^Vaucher/)).toMatch(/yuklangan 29-dekabr, oxirgi ariza 26-dekabrhar 7 kunda yangilang$/);
    // The strip above the figures of the other pages counts from the same day.
    renderApp(<StaleBanner />, { data: { "/api/meta": meta(sources) } });
    expect(screen.getByText("Lidlar (Telegram): 9 kundan beri yangilanmagan.")).toBeInTheDocument();
  });

  test("a page after the last one leads to the last one", async () => {
    answers.set("/api/meta", meta([]));
    answers.set("/api/imports?page=99&page_size=20", { ...history([], 41), page: 99 });
    answers.set("/api/imports?page=3&page_size=20", { ...history([batch], 41), page: 3 });
    const { router } = open("/import?page=99");
    expect(await screen.findByRole("link", { name: /vaucherlar\.xlsx/ })).toBeInTheDocument();
    expect(router.state.location.search).toBe("?page=3");
    expect(screen.getByText("41–41, jami 41")).toBeInTheDocument();
  });

  test("a chosen file is sent and opens its own page; without a connection it can be tried again", async () => {
    answers.set("/api/meta", meta([]));
    answers.set("/api/imports?page=1&page_size=20", history([]));
    const send = vi.mocked(uploadForm).mockReset();
    send.mockRejectedValueOnce(new ApiError(0, "network"));
    send.mockResolvedValueOnce({ ...batch, duplicate: false });
    const user = userEvent.setup();
    const { router } = open();
    await chooseFile(user, "aloqa.csv");
    expect(await screen.findByRole("alert")).toHaveTextContent("«aloqa.csv» yuklanmadi");
    await user.click(screen.getByRole("button", { name: "Qayta urinish" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/import/7"));
    expect(send).toHaveBeenCalledTimes(2);
  });

  test("a history that was still on its way when the file went up is asked for once more", async () => {
    let arrive: (list: unknown) => void = () => undefined;
    const PAGE = "/api/imports?page=1&page_size=20";
    answers.set("/api/meta", meta([]));
    answers.set(PAGE, new Promise((resolve) => (arrive = resolve)));
    vi.mocked(uploadForm).mockReset().mockImplementation(() => {
      answers.set(PAGE, history([batch]));
      // On a slow connection the old list comes right after the answer about the file.
      queueMicrotask(() => arrive(history([])));
      return Promise.resolve({ ...batch, duplicate: false });
    });
    const user = userEvent.setup();
    const { router } = open();
    await chooseFile(user, "vaucherlar.csv");
    await waitFor(() => expect(router.state.location.pathname).toBe("/import/7"));
    await act(() => router.navigate("/import"));
    expect(await screen.findByRole("link", { name: /vaucherlar\.xlsx/ })).toBeInTheDocument();
  });

  test("a file that the server refuses is not offered once more, only another one", async () => {
    answers.set("/api/meta", meta([]));
    answers.set("/api/imports?page=1&page_size=20", history([]));
    const send = vi.mocked(uploadForm).mockReset();
    send.mockRejectedValueOnce(new ApiError(413, "file_too_large", { max_mb: 50 }));
    send.mockResolvedValueOnce({ ...batch, duplicate: false });
    const user = userEvent.setup();
    const { router } = open();
    await chooseFile(user, "katta.csv");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("50 MB");
    expect(screen.queryByRole("button", { name: "Qayta urinish" })).toBeNull();
    await chooseFile(user, "kichik.csv", within(alert).getByLabelText<HTMLInputElement>("Boshqa fayl yuklash"));
    await waitFor(() => expect(router.state.location.pathname).toBe("/import/7"));
    expect((send.mock.calls[1]?.[1].get("file") as File).name).toBe("kichik.csv");
  });
});
