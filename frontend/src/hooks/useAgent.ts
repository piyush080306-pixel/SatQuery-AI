import { useMutation, useQueryClient } from "@tanstack/react-query";
import { agentApi, analysisApi } from "../services/endpoints";
import type { AnalysisResult } from "../types/api";
import { useConsoleStore } from "../store/consoleStore";

/** Run the agentic controller on a natural-language query (synchronous). */
export function useAgentQuery() {
  const client = useQueryClient();
  const setLastResult = useConsoleStore((s) => s.setLastResult);
  const setLastQuery = useConsoleStore((s) => s.setLastQuery);
  const setRunning = useConsoleStore((s) => s.setRunning);

  return useMutation({
    mutationFn: (payload: { query: string; image_ids: string[] }) =>
      agentApi.query({ ...payload, background: false }),
    onMutate: (variables) => {
      setRunning(true);
      setLastQuery(variables.query);
      setLastResult(null);
    },
    onSuccess: (data) => {
      if (data.result) setLastResult(data.result);
      client.invalidateQueries({ queryKey: ["history"] });
    },
    onSettled: () => setRunning(false),
  });
}

/** Direct single-image / pairwise analysis (bypasses the controller). */
export function useDirectAnalysis() {
  const client = useQueryClient();
  const setLastResult = useConsoleStore((s) => s.setLastResult);
  const setRunning = useConsoleStore((s) => s.setRunning);

  const finish = (result: AnalysisResult) => {
    setLastResult(result);
    client.invalidateQueries({ queryKey: ["history"] });
  };

  const vqa = useMutation({
    mutationFn: analysisApi.vqa,
    onMutate: () => setRunning(true),
    onSuccess: finish,
    onSettled: () => setRunning(false),
  });
  const caption = useMutation({
    mutationFn: analysisApi.caption,
    onMutate: () => setRunning(true),
    onSuccess: finish,
    onSettled: () => setRunning(false),
  });
  const grounding = useMutation({
    mutationFn: analysisApi.grounding,
    onMutate: () => setRunning(true),
    onSuccess: finish,
    onSettled: () => setRunning(false),
  });
  const changeDetection = useMutation({
    mutationFn: analysisApi.changeDetection,
    onMutate: () => setRunning(true),
    onSuccess: finish,
    onSettled: () => setRunning(false),
  });
  const opticalSar = useMutation({
    mutationFn: analysisApi.opticalSar,
    onMutate: () => setRunning(true),
    onSuccess: finish,
    onSettled: () => setRunning(false),
  });

  return { vqa, caption, grounding, changeDetection, opticalSar };
}
