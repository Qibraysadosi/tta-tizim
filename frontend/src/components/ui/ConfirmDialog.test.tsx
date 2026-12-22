import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { renderApp } from "@/test-utils";
import { ConfirmDialog } from "./ConfirmDialog";

const question = (busy = false) => {
  const [onClose, onConfirm] = [vi.fn(), vi.fn()];
  renderApp(
    <ConfirmDialog open onClose={onClose} title="Hisobot o'chirilsinmi?" confirm="O'chirish" onConfirm={onConfirm} busy={busy}>
      «Kunlik xulosa.pdf» fayli o'chadi.
    </ConfirmDialog>,
  );
  return { onClose, onConfirm };
};

test("Enter right after opening harms nothing: the focus is on the way out", async () => {
  const { onClose, onConfirm } = question();
  expect(screen.getByRole("dialog", { name: "Hisobot o'chirilsinmi?" })).toHaveTextContent("«Kunlik xulosa.pdf» fayli o'chadi.");
  expect(screen.getByRole("button", { name: "Bekor qilish" })).toHaveFocus();
  await userEvent.keyboard("{Enter}");
  expect(onClose).toHaveBeenCalledOnce();
  expect(onConfirm).not.toHaveBeenCalled();
});

test("the button is called like the action, and works once", async () => {
  const { onConfirm } = question();
  await userEvent.click(screen.getByRole("button", { name: "O'chirish" }));
  expect(onConfirm).toHaveBeenCalledOnce();
});

test("while it is being done nobody can order it again", async () => {
  const { onConfirm } = question(true);
  const button = screen.getByRole("button", { name: "O'chirish" });
  expect(button).toHaveAttribute("aria-busy", "true");
  await userEvent.click(button);
  expect(onConfirm).not.toHaveBeenCalled();
});
