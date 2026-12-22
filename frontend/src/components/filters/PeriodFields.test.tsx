import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { type PeriodChoice, PeriodFields } from "./PeriodFields";

beforeEach(() => vi.setSystemTime(new Date("2026-12-22T04:41:00Z")));
afterEach(() => vi.useRealTimers());

function open(from: string, to: string) {
  const chosen: PeriodChoice[] = [];
  function Probe() {
    const [value, setValue] = useState<PeriodChoice>({ period: "custom", from, to });
    chosen.push(value);
    return <PeriodFields value={value} onChange={setValue} />;
  }
  render(<Probe />);
  return () => chosen.at(-1);
}

/** What Chrome reports while "12/10/2026" is typed over 20 November. */
const TYPED = ["2026-01-20", "2026-12-20", "2026-12-01", "2026-12-10", "0002-12-10", "0020-12-10", "0202-12-10", "2026-12-10"];

test("typing one date does not spoil the other", () => {
  const choice = open("2026-11-05", "2026-11-20");
  const end = screen.getByLabelText("Tugashi");
  for (const value of TYPED) fireEvent.change(end, { target: { value } });
  fireEvent.blur(end);
  expect(choice()).toEqual({ period: "custom", from: "2026-11-05", to: "2026-12-10" });
});

test("a start after the end moves the end along", () => {
  const choice = open("2026-11-05", "2026-11-20");
  fireEvent.change(screen.getByLabelText("Boshlanishi"), { target: { value: "2026-12-01" } });
  expect(choice()).toEqual({ period: "custom", from: "2026-12-01", to: "2026-12-01" });
});

test("a named period also gives the dates that a custom one starts from", () => {
  const choice = open("2026-12-16", "2026-12-22");
  fireEvent.click(screen.getByRole("button", { name: "30 kun" }));
  fireEvent.click(screen.getByRole("button", { name: "Boshqa davr" }));
  expect(choice()).toEqual({ period: "custom", from: "2026-11-23", to: "2026-12-22" });
});
