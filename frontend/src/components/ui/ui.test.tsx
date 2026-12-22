import { useQuery } from "@tanstack/react-query";
import { act, fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, test, vi } from "vitest";
import { ApiError } from "@/api/errors";
import type { Meta } from "@/api/meta";
import { showToast } from "@/lib/toast";
import { renderApp, showWideLayout } from "@/test-utils";
import { StatusBadge } from "./Badge";
import { type Column, DataTable } from "./DataTable";
import { Dialog } from "./Dialog";
import { Checkbox, Select, TextArea } from "./fields";
import { Pagination } from "./Pagination";
import { SearchInput } from "./SearchInput";
import { StaleBanner } from "./StaleBanner";
import { type Delta, StatTile } from "./StatTile";
import { NoData, QueryView } from "./states";
import { StatusStrip } from "./StatusStrip";
import { Toaster } from "./Toaster";

afterEach(() => vi.useRealTimers());

/** Lets time pass and React show the result. */
const pass = (ms: number) => act(() => void vi.advanceTimersByTime(ms));

describe("StatTile", () => {
  const tile = (delta: Delta) => {
    const { container, unmount } = renderApp(<StatTile label="Qarovsiz lidlar" value="17" delta={delta} />);
    const text = container.textContent;
    const tone = /text-(success|danger)/.exec(container.innerHTML)?.[1] ?? "neutral";
    unmount();
    return `${text} [${tone}]`;
  };

  test("says the direction in words and judges it by what is good for this figure", () => {
    expect(tile({ value: 0.21, goodWhen: "down" })).toBe("Qarovsiz lidlar17oldingi davrdan 21% ko'p [danger]");
    expect(tile({ value: -0.08, goodWhen: "down" })).toBe("Qarovsiz lidlar17oldingi davrdan 8% kam [success]");
    expect(tile({ value: 0.12, goodWhen: "up", comparedTo: "kechagidan" })).toBe(
      "Qarovsiz lidlar17kechagidan 12% ko'p [success]",
    );
    expect(tile({ value: -0.032, kind: "points", goodWhen: "up" })).toBe(
      "Qarovsiz lidlar17oldingi davrdan 3,2 foiz bandga kam [danger]",
    );
    expect(tile({ value: 0.5, goodWhen: "none" })).toBe("Qarovsiz lidlar17oldingi davrdan 50% ko'p [neutral]");
  });

  test("a change that rounds to zero is no change; an unknown one is not mentioned", () => {
    expect(tile({ value: 0.0004, goodWhen: "up" })).toBe("Qarovsiz lidlar17o'zgarmagan [neutral]");
    expect(tile({ value: null, goodWhen: "up" })).toBe("Qarovsiz lidlar17 [neutral]");
  });

  test("with an address the whole tile is a link", () => {
    renderApp(<StatTile label="Bugungi lidlar" value="148" to="/lidlar?period=today" />);
    expect(screen.getByRole("link", { name: "Bugungi lidlar 148" })).toHaveAttribute("href", "/lidlar?period=today");
  });
});

describe("DataTable", () => {
  interface Row {
    name: string;
    leads: number;
    minutes: number | null;
  }
  const rows: Row[] = [
    { name: "Malika", leads: 9, minutes: null },
    { name: "Aziza", leads: 40, minutes: 12 },
    { name: "Sardor", leads: 25, minutes: 7 },
  ];
  const columns: Column<Row>[] = [
    { key: "name", header: "Operator", cell: (row) => row.name, sortValue: (row) => row.name },
    { key: "leads", header: "Lidlar", cell: (row) => row.leads, align: "end", sortValue: (row) => row.leads },
    { key: "minutes", header: "Javob", cell: (row) => row.minutes ?? "—", align: "end", sortValue: (row) => row.minutes },
  ];
  const table = (extra: Partial<Parameters<typeof DataTable<Row>>[0]> = {}) => (
    <DataTable
      caption="Operatorlar"
      columns={columns}
      rows={rows}
      rowKey={(row) => row.name}
      rowLink={(row) => `/lidlar?operator=${row.name}`}
      {...extra}
    />
  );
  const names = () => screen.getAllByRole("link").map((link) => link.textContent.replace(/(Lidlar|\d).*/, ""));

  test("sorts by a click on the header: figures from the largest, unknown ones last", async () => {
    showWideLayout();
    renderApp(table());
    expect(names()).toEqual(["Malika", "Aziza", "Sardor"]);

    await userEvent.click(screen.getByRole("button", { name: "Javob" }));
    expect(names()).toEqual(["Aziza", "Sardor", "Malika"]);
    expect(screen.getByRole("columnheader", { name: "Javob" })).toHaveAttribute("aria-sort", "descending");
    await userEvent.click(screen.getByRole("button", { name: "Javob" }));
    expect(names()).toEqual(["Sardor", "Aziza", "Malika"]);

    await userEvent.click(screen.getByRole("button", { name: "Operator" }));
    expect(names()).toEqual(["Aziza", "Malika", "Sardor"]);
  });

  test("leaves the order to the server when the page controls it", async () => {
    showWideLayout();
    const onSortChange = vi.fn();
    renderApp(table({ sort: { key: "name", descending: false }, onSortChange }));
    expect(names()).toEqual(["Malika", "Aziza", "Sardor"]);
    await userEvent.click(screen.getByRole("button", { name: "Lidlar" }));
    expect(onSortChange).toHaveBeenCalledExactlyOnceWith({ key: "leads", descending: true });
  });

  test("a click anywhere in a row opens it", async () => {
    showWideLayout();
    const { router } = renderApp(table());
    await userEvent.click(screen.getByRole("cell", { name: "25" }));
    expect(router.state.location.search).toBe("?operator=Sardor");
  });

  test("on a phone every row is one link, and sorting has its own control", async () => {
    renderApp(table({ initialSort: { key: "leads", descending: true } }));
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(names()).toEqual(["Aziza", "Sardor", "Malika"]);
    expect(screen.getByRole("link", { name: /Malika/ })).toHaveTextContent("MalikaLidlar9Javob—");

    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Saralash" }), "name");
    expect(names()).toEqual(["Aziza", "Malika", "Sardor"]);
    await userEvent.click(screen.getByRole("button", { name: "Kamayish tartibida saralash" }));
    expect(names()).toEqual(["Sardor", "Malika", "Aziza"]);
  });
});

test("Pagination says which rows are shown and stops at the ends", async () => {
  const onPageChange = vi.fn();
  const { unmount } = renderApp(<Pagination page={26} pageSize={50} total={1284} onPageChange={onPageChange} />);
  expect(screen.getByText("1 251–1 284, jami 1 284")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Keyingi" })).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: "Oldingi" }));
  expect(onPageChange).toHaveBeenCalledExactlyOnceWith(25);
  unmount();

  renderApp(<Pagination page={1} pageSize={50} total={50} onPageChange={onPageChange} />);
  expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
});

test("SearchInput waits for a pause, but Enter and the clear button act at once", () => {
  vi.useFakeTimers();
  const onSearch = vi.fn();
  renderApp(<SearchInput label="Ism yoki telefon" delay={350} onSearch={onSearch} />);
  const field = screen.getByRole("searchbox", { name: "Ism yoki telefon" });

  for (const value of ["a", "al", "ali"]) {
    fireEvent.change(field, { target: { value } });
    vi.advanceTimersByTime(100);
  }
  expect(onSearch).not.toHaveBeenCalled();
  vi.advanceTimersByTime(250);
  expect(onSearch.mock.calls).toEqual([["ali"]]);

  fireEvent.change(field, { target: { value: "aliyev" } });
  fireEvent.keyDown(field, { key: "Enter" });
  expect(onSearch).toHaveBeenLastCalledWith("aliyev");

  fireEvent.click(screen.getByRole("button", { name: "Qidiruvni tozalash" }));
  expect(onSearch).toHaveBeenLastCalledWith("");
  expect(field).toHaveValue("");
  vi.runAllTimers();
  expect(onSearch).toHaveBeenCalledTimes(3);
});

test("fields are named by their label only and described by the line under them", () => {
  renderApp(
    <>
      <Checkbox label="Hamma muassasalar" hint="Boshqa markazlar ham qo'shiladi" />
      <TextArea label="Yozilishlari" hint="Har qatorga bittadan" />
      <Select label="Tuman" options={[]} hint="Ixtiyoriy" error="Tumanni tanlang" />
    </>,
  );
  expect(screen.getByRole("checkbox", { name: "Hamma muassasalar" })).toHaveAccessibleDescription(
    "Boshqa markazlar ham qo'shiladi",
  );
  expect(screen.getByRole("textbox", { name: "Yozilishlari" })).toHaveAccessibleDescription("Har qatorga bittadan");
  const select = screen.getByRole("combobox", { name: "Tuman" });
  expect(select).toBeInvalid();
  expect(select).toHaveAccessibleDescription("Tumanni tanlang"); // the error takes the place of the hint
});

test("Dialog mounts its content only while open and closes on its button", async () => {
  const onClose = vi.fn();
  const content = (open: boolean) => (
    <Dialog open={open} onClose={onClose} title="Filtrlar">
      <input aria-label="ichida" data-autofocus />
    </Dialog>
  );
  const { unmount } = renderApp(content(false));
  expect(screen.queryByLabelText("ichida")).not.toBeInTheDocument();
  unmount();

  renderApp(content(true));
  expect(screen.getByRole("dialog", { name: "Filtrlar" })).toBeInTheDocument();
  expect(screen.getByLabelText("ichida")).toHaveFocus();
  await userEvent.click(screen.getByRole("button", { name: "Yopish" }));
  expect(onClose).toHaveBeenCalledOnce();
});

test("Toaster shows messages from anywhere and takes them away again", () => {
  vi.useFakeTimers();
  renderApp(<Toaster />);
  // jsdom hides popovers but cannot open them.
  const box = screen.getByRole("status", { hidden: true });
  act(() => {
    showToast("Parol almashtirildi.");
    showToast("Fayl ochilmadi.", "error");
  });
  expect(box).toHaveTextContent("Parol almashtirildi.Fayl ochilmadi.");
  pass(5_000);
  expect(box).toHaveTextContent(/^Fayl ochilmadi\.$/);
  pass(5_000);
  expect(box).toBeEmptyDOMElement();
});

describe("lead statuses", () => {
  test("null and unknown codes are shown as no status", () => {
    renderApp(
      <>
        <StatusBadge status="rad_etdi" />
        <StatusBadge status={null} />
        <StatusBadge status="yangi_kod" />
      </>,
    );
    expect(screen.getByText("Rad etdi")).toBeInTheDocument();
    expect(screen.getAllByText("Holatsiz")).toHaveLength(2);
  });

  test("the strip describes itself and has no parts without data", () => {
    const { unmount } = renderApp(<StatusStrip counts={{ keladi: 3, none: 1 }} />);
    const strip = screen.getByRole("img", { name: "Holatlar taqsimoti: Keladi 3 (75%), Holatsiz 1 (25%)" });
    expect(strip.children).toHaveLength(2);
    unmount();
    renderApp(<StatusStrip counts={{}} />);
    expect(screen.getByRole("img", { name: /ma'lumot yo'q/ }).children).toHaveLength(0);
  });
});

describe("nothing to show", () => {
  test("tells an administrator which file to upload, and others whom to ask", () => {
    const { unmount } = renderApp(<NoData source="ads" />, { role: "admin" });
    expect(screen.getByText(/Meta reklama kabinetidan hisobotni CSV/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Import sahifasini ochish" })).toHaveAttribute("href", "/import");
    unmount();

    renderApp(<NoData source="ads" />, { role: "rahbar" });
    expect(screen.getByText("Faylni administrator yuklaydi.")).toBeInTheDocument();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });

  test("QueryView goes from loading to an error with a retry, then to data", async () => {
    const load = vi.fn<() => Promise<string>>().mockRejectedValueOnce(new ApiError(0, "network")).mockResolvedValue("148");
    function Probe() {
      const query = useQuery({ queryKey: ["probe"], queryFn: load });
      return <QueryView query={query}>{(text) => <p>{text}</p>}</QueryView>;
    }
    renderApp(<Probe />);
    expect(screen.getByRole("status")).toHaveTextContent("Yuklanmoqda");
    expect(await screen.findByRole("alert")).toHaveTextContent("Server javob bermadi. Internet aloqasini tekshiring.");
    await userEvent.click(screen.getByRole("button", { name: "Qayta urinish" }));
    expect(await screen.findByText("148")).toBeInTheDocument();
  });
});

test("StaleBanner names only the outdated sources of this page", () => {
  vi.setSystemTime(new Date("2026-12-22T04:41:00Z"));
  const meta: Meta = {
    organization: null,
    courses: [],
    districts: [],
    sources: [],
    operators: [],
    first_day: null,
    last_day: null,
    freshness: [
      { kind: "telegram", last_import_at: "2026-12-22T01:00:00Z", is_stale: false, limit_days: 2 },
      { kind: "voucher", last_import_at: "2026-12-12T20:00:00Z", is_stale: true, limit_days: 7 },
      { kind: "ads", last_import_at: null, is_stale: true, limit_days: 3 },
    ],
  };
  const { unmount } = renderApp(<StaleBanner />, { data: { "/api/meta": meta } });
  expect(within(screen.getByRole("list")).getAllByRole("listitem").map((item) => item.textContent)).toEqual([
    "Vaucher ro'yxati: 9 kundan beri yangilanmagan.",
    "Reklama sarfi: hali yuklanmagan.",
  ]);
  unmount();

  renderApp(<StaleBanner kinds={["telegram"]} />, { data: { "/api/meta": meta } });
  expect(screen.queryByRole("list")).not.toBeInTheDocument();
});
