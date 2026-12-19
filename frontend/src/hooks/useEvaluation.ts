import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { evaluationApi } from "../services/endpoints";
import { queryKeys } from "./queryKeys";

export function useEvaluationDatasets() {
  return useQuery({
    queryKey: queryKeys.evaluationDatasets,
    queryFn: evaluationApi.datasets,
    staleTime: 30_000,
  });
}

export function useEvaluationResults(params?: {
  dataset?: string;
  model_name?: string;
  limit?: number;
}) {
  return useQuery({
    queryKey: queryKeys.evaluationResults(params as Record<string, unknown>),
    queryFn: () => evaluationApi.results(params),
    staleTime: 5_000,
  });
}

export function useRunEvaluation() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: evaluationApi.run,
    onSuccess: () => client.invalidateQueries({ queryKey: ["evaluation", "results"] }),
  });
}
