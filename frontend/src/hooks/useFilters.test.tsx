import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { renderApp } from "@/test-utils";
import { useFilteredLink, useFilters } from "./useFilters";

beforeEach(() => vi.setSystemTime(new Date("2026-12-22T04:41:00Z")));
afterEach(() => vi.useRealTimers());

function Probe() {
  const { queryString, ids, update, clear } = useFilters();
  const link = useFilteredLink();
  return (
    <>
      <output>{queryString}</output>
      <a href={link("/lidlar", { operator_id: "5" })}>lids</a>
      <a href={link("/voronka")}>funnel</a>
      <button onClick={() => update({ period: "today" })}>today</button>
      <button onClick={() => update({ period: "custom", from: "2026-12-01", to: "2026-12-05" })}>custom</button>
      <button onClick={() => update({ ids: { ...ids, course: [2] } })}>course</button>
      <button onClick={clear}>clear</button>
    </>
  );
}

const show = (at: string) => {
  const { router } = renderApp(<Probe />, { at });
  return {
    press: (name: string) => userEvent.click(screen.getByRole("button", { name })),
    address: () => router.state.location.search,
    query: () => screen.getByRole("status").textContent,
    href: (name: string) => screen.getByRole("link", { name }).getAttribute("href"),
  };
};

test("a change goes to the address and to the API query", async () => {
  const page = show("/");
  expect(page.query()).toBe("from=2026-12-16&to=2026-12-22");

  await page.press("today");
  await page.press("course");
  expect(page.address()).toBe("?period=today&course_id=2");
  expect(page.query()).toBe("from=2026-12-22&to=2026-12-22&course_id=2");

  await page.press("custom");
  expect(page.address()).toBe("?period=custom&from=2026-12-01&to=2026-12-05&course_id=2");
});

test("other parameters of the page stay, but the page number starts again", async () => {
  const page = show("/lidlar?q=ali&page=4&course_id=1");
  await page.press("course");
  expect(page.address()).toBe("?course_id=2&q=ali");
});

test("clearing removes the restrictions and keeps the period", async () => {
  const page = show("/?period=30d&course_id=1&operator_id=0");
  await page.press("clear");
  expect(page.address()).toBe("?period=30d");
});

test("links to other pages carry the filters; a given value replaces the current one", () => {
  const page = show("/operatorlar?period=30d&operator_id=1&operator_id=2&page=3&sort=name");
  expect(page.href("funnel")).toBe("/voronka?period=30d&operator_id=1&operator_id=2");
  expect(page.href("lids")).toBe("/lidlar?period=30d&operator_id=5");
});
