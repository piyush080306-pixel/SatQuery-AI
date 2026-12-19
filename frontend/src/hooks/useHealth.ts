import { useQuery } from "@tanstack/react-query";
import { healthApi } from "../services/endpoints";
import { queryKeys } from "./queryKeys";

/** Backend health / capability probe. Refetches on an interval. */
export function useHealth(enabled = true) {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: healthApi.get,
    enabled,
    refetchInterval: 30_000,
    staleTime: 10_000,
    retry: 1,
  });
}
