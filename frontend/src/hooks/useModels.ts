import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { modelsApi } from "../services/endpoints";
import { queryKeys } from "./queryKeys";

/** Registered model metadata (DB-merged with runtime state). */
export function useModels() {
  return useQuery({
    queryKey: queryKeys.models,
    queryFn: modelsApi.list,
    refetchInterval: 20_000,
    staleTime: 8_000,
  });
}

/** Runtime availability / device telemetry for all models. */
export function useModelStatus() {
  return useQuery({
    queryKey: queryKeys.modelStatus,
    queryFn: modelsApi.status,
    refetchInterval: 15_000,
    staleTime: 5_000,
  });
}

export function useModel(modelId: string | null) {
  return useQuery({
    queryKey: queryKeys.model(modelId ?? ""),
    queryFn: () => modelsApi.get(modelId as string),
    enabled: Boolean(modelId),
  });
}

export function useModelLifecycle() {
  const client = useQueryClient();
  const invalidate = () => {
    client.invalidateQueries({ queryKey: queryKeys.models });
    client.invalidateQueries({ queryKey: queryKeys.modelStatus });
  };

  const load = useMutation({ mutationFn: modelsApi.load, onSuccess: invalidate });
  const unload = useMutation({ mutationFn: modelsApi.unload, onSuccess: invalidate });

  return { load, unload };
}
