import { QueryObserver } from "@tanstack/react-query";
import { afterEach, expect, test, vi } from "vitest";
import { ApiError } from "./errors";
import { createQueryClient } from "./query";

afterEach(() => vi.useRealTimers());

test.each<[string, number, Error]>([
  ["a lost connection", 3, new ApiError(0, "network")],
  ["a failure of the server", 3, new ApiError(503, "server")],
  ["a refusal", 1, new ApiError(403, "forbidden")],
  ["something that does not exist", 1, new ApiError(404, "not_found")],
  ["half a minute of silence", 1, new ApiError(0, "timeout")],
  ["a mistake in our own code", 1, new TypeError("x is undefined")],
])("%s: the server is asked %d time(s)", async (_, times, error) => {
  vi.useFakeTimers();
  const load = vi.fn(() => Promise.reject(error));
  const stop = new QueryObserver(createQueryClient(), { queryKey: ["/api/probe"], queryFn: load }).subscribe(() => undefined);
  await vi.advanceTimersByTimeAsync(60_000);
  expect(load).toHaveBeenCalledTimes(times);
  stop();
});
