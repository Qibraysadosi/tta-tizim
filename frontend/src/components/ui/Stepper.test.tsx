import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { expect, test } from "vitest";
import { renderApp } from "@/test-utils";
import { Stepper } from "./Stepper";

const weeks = [
  { value: "21", label: "Shu hafta", note: "21–22-dekabr" },
  { value: "14", label: "O'tgan hafta", note: "14–20-dekabr" },
  { value: "7", label: "7–13-dekabr" },
];

function Weeks() {
  const [value, setValue] = useState("14");
  return <Stepper label="Hafta" options={weeks} value={value} onChange={setValue} />;
}

const list = () => screen.getByRole("combobox", { name: "Hafta" });
const arrow = (name: string) => screen.getByRole("button", { name: `Hafta: ${name}` });

test("the arrows go to the neighbours: older at the left, newer at the right", async () => {
  renderApp(<Weeks />);
  expect(list()).toHaveDisplayValue("O'tgan hafta, 14–20-dekabr");
  expect([arrow("oldingisi").title, arrow("keyingisi").title]).toEqual(["7–13-dekabr", "Shu hafta, 21–22-dekabr"]);
  await userEvent.click(arrow("oldingisi"));
  expect(list()).toHaveValue("7");
  await userEvent.click(arrow("keyingisi"));
  await userEvent.click(arrow("keyingisi"));
  expect(list()).toHaveValue("21");
});

test("at the end of the list an arrow does nothing, but keeps the focus", async () => {
  renderApp(<Weeks />);
  await userEvent.click(arrow("keyingisi"));
  expect(arrow("keyingisi")).toHaveAttribute("aria-disabled", "true");
  await userEvent.click(arrow("keyingisi"));
  expect(list()).toHaveValue("21");
  expect(arrow("keyingisi")).toHaveFocus();
});

test("the list offers everything, with the dates in the same line", async () => {
  renderApp(<Weeks />);
  expect(within(list()).getAllByRole("option").map((option) => option.textContent)).toEqual([
    "Shu hafta, 21–22-dekabr",
    "O'tgan hafta, 14–20-dekabr",
    "7–13-dekabr",
  ]);
  await userEvent.selectOptions(list(), "7");
  expect(list()).toHaveDisplayValue("7–13-dekabr");
});
