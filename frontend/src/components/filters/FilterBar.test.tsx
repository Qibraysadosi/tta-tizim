import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import type { Meta } from "@/api/meta";
import { renderApp, showWideLayout } from "@/test-utils";
import { FilterBar } from "./FilterBar";

const meta: Meta = {
  organization: null,
  courses: [
    { id: 1, name: "Buxgalteriya", is_active: true },
    { id: 3, name: "Massaj", is_active: true },
  ],
  districts: [],
  sources: [],
  operators: [],
  first_day: "2026-07-01",
  last_day: "2026-12-22",
  has_work: true,
  freshness: [],
};
const show = () =>
  renderApp(<FilterBar fields={["course"]} hasPeriod={false} />, { at: "/guruhlar?period=30d", data: { "/api/meta": meta } });

test("a page without a period offers none: on a phone the options of its only filter are open at once", async () => {
  const { router } = show();
  expect(screen.getAllByRole("button").map((button) => button.textContent)).toEqual(["Kurs"]);
  await userEvent.click(screen.getByRole("button", { name: "Kurs" }));

  const sheet = screen.getByRole("dialog", { name: "Filtrlar" });
  expect(within(sheet).queryByRole("group", { name: "Davr" })).not.toBeInTheDocument();
  await userEvent.click(within(sheet).getByRole("checkbox", { name: "Massaj" }));
  await userEvent.click(within(sheet).getByRole("button", { name: "Ko'rsatish" }));
  // The period of the other pages is not lost on the way
  expect(router.state.location.search).toBe("?period=30d&course_id=3");
  expect(screen.getByRole("button", { name: "«Massaj» filtrini olib tashlash" })).toBeInTheDocument();
});

test("the wide layout has one drop-down and no calendar", () => {
  showWideLayout();
  show();
  expect(screen.getAllByRole("button").map((button) => button.textContent)).toEqual(["Kurs"]);
});
