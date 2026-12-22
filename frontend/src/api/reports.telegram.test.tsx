/** Documents inside Telegram: the page asks for a link, the app downloads from it (TZ 4.16). */
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { Toaster } from "@/components/ui/Toaster";
import { dismissToast, getToasts } from "@/lib/toast";
import { renderApp } from "@/test-utils";
import { useCreateReport, useDownloadReport } from "./reports";

const telegram = vi.hoisted(() => ({ isRecentApp: true, postEvent: vi.fn<(type: string, data: unknown) => void>() }));
vi.mock("@/lib/telegram-bridge", () => ({ isInTelegram: true, onEvent: vi.fn(), postEvent: telegram.postEvent }));
vi.mock("@/lib/telegram", async (load) => ({
  ...(await load<object>()),
  get isRecentApp() {
    return telegram.isRecentApp;
  },
}));

const report = { id: 12, file_name: "Kunlik xulosa 21.12.2026.pdf" };
const LINK = "/api/reports/link/imzoli.havola.12";

let link: () => Response;
let calls: string[];

beforeEach(() => {
  calls = [];
  link = () => Response.json({ path: LINK, expires_in: 300 });
  vi.stubGlobal("fetch", (path: string, { method = "GET" }: RequestInit) => {
    calls.push(`${method} ${path}`);
    return Promise.resolve(path.endsWith("/link") ? link() : Response.json(report, { status: 201 }));
  });
});
afterEach(() => {
  telegram.isRecentApp = true;
  telegram.postEvent.mockClear();
  vi.unstubAllGlobals();
  for (const { id } of getToasts()) dismissToast(id);
});

function Desk() {
  const creation = useCreateReport();
  const download = useDownloadReport();
  return (
    <>
      <button onClick={() => creation.mutate({ kind: "daily_pdf", day: "2026-12-21" })}>Tuzish</button>
      <button onClick={() => download.mutate(report)}>Olish</button>
      <Toaster />
    </>
  );
}

const press = (name: string) => {
  renderApp(<Desk />);
  return userEvent.click(screen.getByRole("button", { name }));
};

test("a new document is offered by the app, and a message says where it stays", async () => {
  await press("Tuzish");
  expect(
    await screen.findByText("Fayl tayyor: Kunlik xulosa 21.12.2026.pdf. Keyinroq uni «Hisobotlar» sahifasidan olsangiz ham bo'ladi."),
  ).toBeInTheDocument();
  expect(calls).toEqual(["POST /api/reports", "POST /api/reports/12/link"]);
  expect(telegram.postEvent).toHaveBeenCalledExactlyOnceWith("web_app_request_file_download", {
    url: `${window.location.origin}${LINK}`,
    file_name: report.file_name,
  });
});

test("an app that is too old for this opens the link in the browser of the phone", async () => {
  telegram.isRecentApp = false;
  await press("Olish");
  await vi.waitFor(() =>
    expect(telegram.postEvent).toHaveBeenCalledExactlyOnceWith("web_app_open_link", { url: `${window.location.origin}${LINK}` }),
  );
  expect(getToasts()).toEqual([]);
});

test("without a link nothing is offered, and the reason is told", async () => {
  link = () => Response.json({ detail: { code: "report_file_missing", params: {} } }, { status: 404 });
  await press("Olish");
  expect(await screen.findByText("Hisobot fayli serverda topilmadi. Hisobotni qaytadan tuzing.")).toBeInTheDocument();
  expect(telegram.postEvent).not.toHaveBeenCalled();
});
