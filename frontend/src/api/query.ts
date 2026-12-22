import { QueryClient, useQuery, type UseQueryOptions, type UseQueryResult } from "@tanstack/react-query";
import { api } from "./client";
import { ApiError } from "./errors";

const MINUTE = 60_000;

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      // "always": without a connection a call must fail and say so, not wait silently.
      mutations: { networkMode: "always" },
      queries: {
        networkMode: "always",
        staleTime: MINUTE,
        // Asking again helps when the connection dropped, not when the server refused the request. After a "timeout"
        // the user has waited long enough and decides.
        retry: (failures, error) =>
          failures < 2 && error instanceof ApiError && (error.code === "network" || error.status >= 500),
      },
    },
  });
}

/**
 * Data of a GET endpoint; the address itself is the cache key. While other filters load, the previous answer stays
 * on the screen (`isPlaceholderData` is true then), so tiles and charts do not flash. Only an answer of the same
 * endpoint may do that: the card of one person must not stand under the address of another.
 */
export function useApiQuery<Result>(
  path: string,
  options: Pick<UseQueryOptions<Result, Error, Result, [string]>, "staleTime" | "enabled" | "refetchInterval"> = {},
): UseQueryResult<Result> {
  const endpoint = path.split("?")[0];
  return useQuery<Result, Error, Result, [string]>({
    queryKey: [path],
    queryFn: ({ signal }) => api.get<Result>(path, signal),
    placeholderData: (previous, query) => (query?.queryKey[0]?.split("?")[0] === endpoint ? previous : undefined),
    ...options,
  });
}
