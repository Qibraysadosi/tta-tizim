/** Places of a phone row that hold more than text: a folded part and buttons. */
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { renderApp, showWideLayout } from "@/test-utils";
import { type Column, DataTable } from "./DataTable";

interface Advert {
  name: string;
  spend: number;
  clicks: number;
}

const adverts: Advert[] = [
  { name: "Massaj", spend: 173, clicks: 1635 },
  { name: "Vizaj", spend: 97, clicks: 791 },
];

const name: Column<Advert> = { key: "name", header: "Kampaniya", cell: (row) => row.name };
const spend: Column<Advert> = { key: "spend", header: "Sarf", align: "end", cell: (row) => row.spend, phone: "aside" };
const clicks: Column<Advert> = { key: "clicks", header: "Bosishlar", align: "end", cell: (row) => row.clicks, phone: "more" };

const table = (columns: Column<Advert>[], extra: Partial<Parameters<typeof DataTable<Advert>>[0]> = {}) => (
  <DataTable caption="Kampaniyalar" columns={columns} rows={adverts} rowKey={(row) => row.name} {...extra} />
);

test("`more` is folded on a phone until the row is tapped; the wide table shows it at once", async () => {
  const { unmount } = renderApp(table([name, spend, clicks]));
  const [first, second] = screen.getAllByRole("listitem");
  if (!first || !second) throw new Error("two rows were expected");
  expect(within(first).getByText("1635")).not.toBeVisible();
  await userEvent.click(within(first).getByText("Massaj"));
  expect(within(first).getByText("1635")).toBeVisible();
  expect(within(first).getByText("Bosishlar")).toBeVisible();
  expect(within(second).getByText("791")).not.toBeVisible();
  unmount();

  showWideLayout();
  renderApp(table([name, spend, clicks]));
  expect(screen.getAllByRole("columnheader").map((header) => header.textContent)).toEqual(["Kampaniya", "Sarf", "Bosishlar"]);
  expect(screen.getByRole("cell", { name: "1635" })).toBeVisible();
});

test("`actions` stand beside the link of the row, not inside it, and do not open the row", async () => {
  const remove = vi.fn<(name: string) => void>();
  const actions: Column<Advert> = {
    key: "actions",
    header: "Amallar",
    cell: (row) => <button onClick={() => remove(row.name)}>{`O'chirish: ${row.name}`}</button>,
    phone: "actions",
  };
  const linked = () => table([name, actions], { rowLink: (row) => `/${row.name}` });

  const { unmount, router } = renderApp(linked(), { at: "/royxat" });
  expect(screen.getAllByRole("link").map((link) => link.textContent)).toEqual(["Massaj", "Vizaj"]);
  await userEvent.click(screen.getByRole("button", { name: "O'chirish: Vizaj" }));
  expect(router.state.location.pathname).toBe("/royxat");
  unmount();

  showWideLayout();
  const wide = renderApp(linked(), { at: "/royxat" });
  await userEvent.click(screen.getByRole("button", { name: "O'chirish: Massaj" }));
  expect(wide.router.state.location.pathname).toBe("/royxat");
  expect(remove.mock.calls).toEqual([["Vizaj"], ["Massaj"]]);
});
