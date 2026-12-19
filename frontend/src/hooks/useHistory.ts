import { useQuery } from "@tanstack/react-query";
import { agentApi, historyApi } from "../services/endpoints";
import { queryKeys } from "./queryKeys";

export interface HistoryParams {
  task_type?: string;
  status?: string;
  limit?: number;
  offset?: number;
}

export function useHistory(params: HistoryParams = {}) {
  return useQuery({
    queryKey: queryKeys.history(params as Record<string, unknown>),
    queryFn: () => historyApi.list(params),
    staleTime: 5_000,
  });
}

export function useAnalysis(analysisId: string | null) {
  return useQuery({
    queryKey: queryKeys.analysis(analysisId ?? ""),
    queryFn: () => historyApi.get(analysisId as string),
    enabled: Boolean(analysisId),
  });
}

/** Observable execution trace for a persisted analysis, by execution id. */
export function useExecutionTrace(executionId: string | null) {
  return useQuery({
    queryKey: ["trace", executionId ?? ""] as const,
    queryFn: () => agentApi.trace(executionId as string),
    enabled: Boolean(executionId),
    retry: 0,
  });
}
