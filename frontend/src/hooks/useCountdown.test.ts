import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { useCountdown } from "./useCountdown";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

/** Lets time pass and React show the result. */
const pass = (ms: number) => act(() => void vi.advanceTimersByTime(ms));

test("counts down to zero and stops", () => {
  const { result } = renderHook(() => useCountdown());
  expect(result.current[0]).toBe(0);

  act(() => result.current[1](3));
  expect(result.current[0]).toBe(3);
  pass(1_000);
  expect(result.current[0]).toBe(2);
  pass(5_000);
  expect(result.current[0]).toBe(0);
  expect(vi.getTimerCount()).toBe(0);
});

test("goes by the clock when the phone was asleep and no timer ran", () => {
  const { result } = renderHook(() => useCountdown());
  act(() => result.current[1](600));
  vi.setSystemTime(Date.now() + 598_000);
  pass(250);
  expect(result.current[0]).toBe(2);
});
