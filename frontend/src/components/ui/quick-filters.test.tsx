/** What stands above a list: the search field and the chips. */
import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useSearchParams } from "react-router-dom";
import { expect, test, vi } from "vitest";
import { renderApp } from "@/test-utils";
import { SearchInput } from "./SearchInput";
import { ToggleChips } from "./ToggleChips";

const chips = [
  { value: "keladi", label: "Keladi" },
  { value: "none", label: "Holatsiz" },
  { value: "duplicates", label: "Takroriy" },
] as const;

test("ToggleChips: any number can be on, a second tap takes one back", async () => {
  const onChange = vi.fn();
  renderApp(<ToggleChips label="Tezkor filtrlar" chips={chips} selected={["none"]} onChange={onChange} />);
  expect(screen.getByRole("group", { name: "Tezkor filtrlar" })).toBeInTheDocument();
  expect(screen.getAllByRole("button", { pressed: true }).map((chip) => chip.textContent)).toEqual(["Holatsiz"]);

  await userEvent.click(screen.getByRole("button", { name: "Keladi" }));
  await userEvent.click(screen.getByRole("button", { name: "Holatsiz" }));
  expect(onChange.mock.calls).toEqual([[["none", "keladi"]], [[]]]);
});

test("ToggleChips: a chip that a link has switched on is brought into view", () => {
  vi.spyOn(HTMLElement.prototype, "offsetLeft", "get").mockReturnValue(300);
  const show = (selected: "duplicates"[]) => {
    const { unmount } = renderApp(<ToggleChips label="Filtrlar" chips={chips} selected={selected} onChange={vi.fn()} />);
    const { scrollLeft } = screen.getByRole("group");
    unmount();
    return scrollLeft;
  };
  expect(show(["duplicates"])).toBeGreaterThan(200);
  expect(show([])).toBe(0);
});

test("SearchInput keeps a filter that was tapped before the pause was over", () => {
  vi.useFakeTimers();
  const [old, current] = [vi.fn(), vi.fn()];
  const { rerender } = render(<SearchInput label="Ism" delay={350} onSearch={old} />);
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "ali" } });
  rerender(<SearchInput label="Ism" delay={350} onSearch={current} />);
  vi.advanceTimersByTime(350);
  expect(current).toHaveBeenCalledExactlyOnceWith("ali");
  expect(old).not.toHaveBeenCalled();
  vi.useRealTimers();
});

test("SearchInput follows the address, but never changes the text under the fingers", async () => {
  const Search = () => {
    const [params] = useSearchParams();
    return <SearchInput label="Ism" defaultValue={params.get("q") ?? ""} onSearch={() => undefined} />;
  };
  const { router } = renderApp(<Search />, { at: "/?q=ali" });
  const field = screen.getByRole("searchbox");
  expect(field).toHaveValue("ali");
  await act(() => router.navigate("/"));
  expect(field).toHaveValue("");

  field.focus();
  fireEvent.change(field, { target: { value: "vali" } });
  await act(() => router.navigate("/?q=val"));
  expect(field).toHaveValue("vali");
});
