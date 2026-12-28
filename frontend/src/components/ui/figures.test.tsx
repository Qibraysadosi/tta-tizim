/** Figures that call for attention or lead to a list, and rows that place them on a phone. */
import { screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { renderApp } from "@/test-utils";
import { HorizontalBars } from "../charts/HorizontalBars";
import { type Column, DataTable } from "./DataTable";
import { StatTile } from "./StatTile";
import { StatusStrip } from "./StatusStrip";

test("StatTile: what is already bad is red, what can still be put right is amber, and neither is told by colour alone", () => {
  renderApp(
    <>
      <StatTile label="Imtihonga qo'yilmaydi" value="9" tone="attention" />
      <StatTile label="Qarovsiz lidlar" value="17" tone="warning" />
      <StatTile label="Lidlar" value="148" />
    </>,
  );
  const marks = (value: string) => screen.getByText(value).parentElement?.querySelectorAll("svg").length;
  expect(screen.getByText("9")).toHaveClass("text-danger");
  expect(screen.getByText("17")).toHaveClass("text-warn");
  expect(screen.getByText("148").className).not.toMatch(/text-(danger|warn)/);
  expect([marks("9"), marks("17"), marks("148")]).toEqual([1, 1, 0]);
});

test("StatusStrip: the names under it lead to the lists that may be opened and have something in them", () => {
  renderApp(
    <StatusStrip
      legend
      counts={{ keladi: 3, oylayapti: 2, none: 1 }}
      linkTo={(status) => (status === "none" ? undefined : `/lidlar?status=${status}`)}
    />,
  );
  expect(screen.getAllByRole("link").map((link) => [link.textContent, link.getAttribute("href")])).toEqual([
    ["Keladi3", "/lidlar?status=keladi"],
    ["O'ylayapti2", "/lidlar?status=oylayapti"],
  ]);
  // Closed to this user, and empty: both are still told
  expect(screen.getAllByRole("listitem").map((entry) => entry.textContent).slice(2)).toEqual([
    "Ko'tarmadi0",
    "Rad etdi0",
    "Raqam yo'q0",
    "Holatsiz1",
  ]);
});

test("StatusStrip: in a table a strip is as long as its total", () => {
  renderApp(
    <>
      <StatusStrip counts={{ keladi: 10, kotarmadi: 30 }} outOf={80} />
      <StatusStrip counts={{ keladi: 10, kotarmadi: 30 }} />
    </>,
  );
  expect(screen.getAllByRole("img").map((strip) => strip.style.width)).toEqual(["50%", ""]);
});

test("HorizontalBars: «Boshqalar» is counted in the shares, but has no bar and does not shrink the others", () => {
  renderApp(
    <HorizontalBars
      label="Kurslar"
      showShare
      items={[
        { key: 1, name: "Massaj", value: 60 },
        { key: 2, name: "Vizaj", value: 30 },
        { key: "rest", name: "Boshqalar", value: 110, isTail: true },
      ]}
    />,
  );
  const items = screen.getAllByRole("listitem");
  expect(items.map((item) => item.textContent)).toEqual(["Massaj6030%", "Vizaj3015%", "Boshqalar11055%"]);
  expect(items.map((item) => item.querySelector<HTMLElement>("[style]")?.style.width)).toEqual(["100%", "50%", undefined]);
});

test("DataTable: on a phone `corner` ends the second line, and an unknown `line` leaves no gap", () => {
  interface Lead {
    name: string;
    course: string | null;
    district: string;
    time: string;
  }
  const leads: Lead[] = [
    { name: "Aliyev Vali", course: "Massaj", district: "Chilonzor", time: "Bugun 09:12" },
    { name: "Karimova Lola", course: null, district: "Olmazor", time: "Kecha 17:05" },
  ];
  const columns: Column<Lead>[] = [
    { key: "name", header: "Ism", cell: (row) => row.name },
    { key: "time", header: "Vaqti", cell: (row) => row.time, phone: "corner" },
    { key: "course", header: "Kurs", cell: (row) => row.course, phone: "line" },
    { key: "district", header: "Tuman", cell: (row) => row.district, phone: "line" },
  ];
  renderApp(<DataTable caption="Lidlar" columns={columns} rows={leads} rowKey={(row) => row.name} />);
  const rows = within(screen.getByRole("list")).getAllByRole("listitem");
  expect(rows.map((row) => row.textContent)).toEqual([
    "Aliyev ValiMassajChilonzorBugun 09:12",
    "Karimova LolaOlmazorKecha 17:05",
  ]);
  const parts = rows.map((row) => within(row).getByText(/Olmazor|Chilonzor/).parentElement?.childElementCount);
  expect(parts).toEqual([2, 1]);
});
