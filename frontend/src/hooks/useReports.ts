import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { reportsApi } from "../services/endpoints";
import { queryKeys } from "./queryKeys";

export function useReports(analysisId: string | null) {
  return useQuery({
    queryKey: queryKeys.reports(analysisId ?? ""),
    queryFn: () => reportsApi.list(analysisId as string),
    enabled: Boolean(analysisId),
  });
}

export function useGenerateReport() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ analysisId, format }: { analysisId: string; format: "PDF" | "JSON" }) =>
      reportsApi.generate(analysisId, format),
    onSuccess: (_data, variables) =>
      client.invalidateQueries({ queryKey: queryKeys.reports(variables.analysisId) }),
  });
}
