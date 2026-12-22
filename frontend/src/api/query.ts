import { keepPreviousData, QueryClient, useQuery } from "@tanstack/react-query";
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
        // Asking again helps when the connection dropped, not when the server refused the request.
        retry: (failures, error) => failures < 2 && error instanceof ApiError && (error.status === 0 || error.status >= 500),
      },
    },
  });
}

/**
 * Data of a GET endpoint; the address itself is the cache key. While other filters load, the previous answer stays
 * on the screen (`isPlaceholderData` is true then), so tiles and charts do not flash.
 */
export function useApiQuery<Result>(path: string, options: { staleTime?: number; enabled?: boolean } = {}) {
  return useQuery({
    queryKey: [path],
    queryFn: ({ signal }) => api.get<Result>(path, signal),
    placeholderData: keepPreviousData,
    ...options,
  });
}
