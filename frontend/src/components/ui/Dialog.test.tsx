import { act, fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { Dialog } from "./Dialog";

it("closing a question inside a window leaves the window alone", () => {
  const [onClose, onCloseQuestion] = [vi.fn(), vi.fn()];
  render(
    <Dialog open onClose={onClose} title="Kurs">
      <Dialog open onClose={onCloseQuestion} title="Saqlanmagan">
        Chiqasizmi?
      </Dialog>
    </Dialog>,
  );
  const question = screen.getByRole("dialog", { name: "Saqlanmagan" });
  fireEvent(question, new Event("cancel", { cancelable: true }));
  fireEvent(question, new Event("close"));
  expect(onCloseQuestion).toHaveBeenCalledTimes(2);
  expect(onClose).not.toHaveBeenCalled();
});

it("a window that its owner closes does not ask to be closed a second time", () => {
  const onClose = vi.fn();
  const { rerender } = render(<Dialog open onClose={onClose} title="Kurs" children="Matn" />);
  rerender(<Dialog open={false} onClose={onClose} title="Kurs" children="Matn" />);
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(onClose).not.toHaveBeenCalled();
});

it("comes back when the browser has closed it and its owner wants it open", () => {
  const onClose = vi.fn();
  render(<Dialog open onClose={onClose} title="Kurs" children="Saqlanmagan matn" />);
  // The second press of Esc in a row, or "back" of an Android phone, cannot be refused.
  act(() => {
    screen.getByRole<HTMLDialogElement>("dialog").close();
  });
  expect(onClose).toHaveBeenCalledOnce();
  expect(screen.getByRole("dialog", { name: "Kurs" })).toBeVisible();
});
