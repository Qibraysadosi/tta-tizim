import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { renderApp } from "@/test-utils";
import { type ParamPatch, pageNumber, patchParams, usePageParams } from "./usePageParams";

const patched = (address: string, patch: ParamPatch) => patchParams(new URLSearchParams(address), patch).toString();

test("a patch replaces, removes and repeats parameters and leaves the others alone", () => {
  expect(patched("mark=pace&course_id=3", { mark: ["impossible", "pace"] })).toBe("course_id=3&mark=impossible&mark=pace");
  expect(patched("mark=pace&mark=impossible&q=ali", { mark: null })).toBe("q=ali");
  expect(patched("q=ali", {})).toBe("q=ali");
});

test("the number of the page: anything unusable is the first one", () => {
  const numbers = ["page=7", "page=0", "page=-2", "page=abc", "page=99999999", ""].map((text) =>
    pageNumber(new URLSearchParams(text)),
  );
  expect(numbers).toEqual([7, 1, 1, 1, 1, 1]);
});

test("a change starts the list again; only a new page of it goes to the top of the screen", async () => {
  const scrolled = vi.fn();
  function Probe() {
    const [params, change] = usePageParams();
    return (
      <>
        <output>{params.toString()}</output>
        <button onClick={() => change({ result: "found" })}>found</button>
        <button onClick={() => change({ page: "2" })}>next</button>
      </>
    );
  }
  const { router } = renderApp(<Probe />, { at: "/vaucher?course_id=3&page=5" });
  router.subscribe(({ preventScrollReset }) => {
    scrolled(!preventScrollReset);
  });

  await userEvent.click(screen.getByRole("button", { name: "found" }));
  expect(router.state.location.search).toBe("?course_id=3&result=found");
  expect(scrolled).toHaveBeenLastCalledWith(false);

  await userEvent.click(screen.getByRole("button", { name: "next" }));
  expect(router.state.location.search).toBe("?course_id=3&result=found&page=2");
  expect(scrolled).toHaveBeenLastCalledWith(true);
});
