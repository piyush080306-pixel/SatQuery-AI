/** Centralised React Query key factory. */
export const queryKeys = {
  health: ["health"] as const,
  images: (params?: Record<string, unknown>) => ["images", params ?? {}] as const,
  image: (id: string) => ["image", id] as const,
  models: ["models"] as const,
  modelStatus: ["models", "status"] as const,
  model: (id: string) => ["model", id] as const,
  history: (params?: Record<string, unknown>) => ["history", params ?? {}] as const,
  analysis: (id: string) => ["analysis", id] as const,
  evaluationDatasets: ["evaluation", "datasets"] as const,
  evaluationResults: (params?: Record<string, unknown>) =>
    ["evaluation", "results", params ?? {}] as const,
  reports: (analysisId: string) => ["reports", analysisId] as const,
};
