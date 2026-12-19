/**
 * Typed wrappers around every backend endpoint the frontend consumes.
 * Keeping all route knowledge here means components never build URLs by hand.
 */
import { apiClient } from "./api";
import type {
  AgentQueryResponse,
  AnalysisRead,
  AnalysisResult,
  EvaluationDataset,
  EvaluationResultRead,
  EvaluationRunResult,
  ExecutionStatusRead,
  ExecutionTraceRead,
  HealthResponse,
  HistoryList,
  ImagePairUploadResponse,
  ImageRead,
  ImageUploadResponse,
  ModelInfo,
  ModelStatusResponse,
  ReportRead,
  TokenResponse,
} from "../types/api";

/* ------------------------------------------------------------------ Health */

export const healthApi = {
  async get(): Promise<HealthResponse> {
    const { data } = await apiClient.get<HealthResponse>("/health");
    return data;
  },
};

/* ------------------------------------------------------------------ Images */

export interface UploadImageOptions {
  benchmarkMode?: boolean;
  modality?: string;
  onProgress?: (percent: number) => void;
}

export const imagesApi = {
  async list(params?: { modality?: string; limit?: number; offset?: number }): Promise<ImageRead[]> {
    const { data } = await apiClient.get<ImageRead[]>("/images", { params });
    return data;
  },

  async get(imageId: string): Promise<ImageRead> {
    const { data } = await apiClient.get<ImageRead>(`/images/${encodeURIComponent(imageId)}`);
    return data;
  },

  async upload(file: File, options: UploadImageOptions = {}): Promise<ImageUploadResponse> {
    const form = new FormData();
    form.append("file", file);
    form.append("benchmark_mode", String(options.benchmarkMode ?? false));
    if (options.modality) form.append("modality", options.modality);

    const { data } = await apiClient.post<ImageUploadResponse>("/images/upload", form, {
      headers: { "Content-Type": "multipart/form-data" },
      onUploadProgress: (event) => {
        if (options.onProgress && event.total) {
          options.onProgress(Math.round((event.loaded / event.total) * 100));
        }
      },
    });
    return data;
  },

  async uploadPair(
    fileA: File,
    fileB: File,
    options: UploadImageOptions = {},
  ): Promise<ImagePairUploadResponse> {
    const form = new FormData();
    form.append("file_a", fileA);
    form.append("file_b", fileB);
    form.append("benchmark_mode", String(options.benchmarkMode ?? false));

    const { data } = await apiClient.post<ImagePairUploadResponse>("/images/upload-pair", form, {
      headers: { "Content-Type": "multipart/form-data" },
      onUploadProgress: (event) => {
        if (options.onProgress && event.total) {
          options.onProgress(Math.round((event.loaded / event.total) * 100));
        }
      },
    });
    return data;
  },

  async remove(imageId: string): Promise<{ deleted: boolean; image_id: string }> {
    const { data } = await apiClient.delete<{ deleted: boolean; image_id: string }>(
      `/images/${encodeURIComponent(imageId)}`,
    );
    return data;
  },
};

/* ---------------------------------------------------------------- Analysis */

export interface VQARequest {
  image_id: string;
  question: string;
}

export interface CaptionRequest {
  image_id: string;
  detailed?: boolean;
}

export interface GroundingRequest {
  image_id: string;
  query: string;
}

export interface ChangeDetectionRequest {
  image_id_a: string;
  image_id_b: string;
  threshold?: number;
  classify_semantics?: boolean;
  model_name?: "Siamese-U-Net" | "ChangeFormer";
}

export interface OpticalSARRequest {
  optical_image_id: string;
  sar_image_id: string;
  task?: string;
}

export const analysisApi = {
  async vqa(payload: VQARequest): Promise<AnalysisResult> {
    const { data } = await apiClient.post<AnalysisResult>("/analyze/vqa", payload);
    return data;
  },
  async caption(payload: CaptionRequest): Promise<AnalysisResult> {
    const { data } = await apiClient.post<AnalysisResult>("/analyze/caption", payload);
    return data;
  },
  async grounding(payload: GroundingRequest): Promise<AnalysisResult> {
    const { data } = await apiClient.post<AnalysisResult>("/analyze/grounding", payload);
    return data;
  },
  async changeDetection(payload: ChangeDetectionRequest): Promise<AnalysisResult> {
    const { data } = await apiClient.post<AnalysisResult>("/analyze/change-detection", payload);
    return data;
  },
  async opticalSar(payload: OpticalSARRequest): Promise<AnalysisResult> {
    const { data } = await apiClient.post<AnalysisResult>("/analyze/optical-sar", payload);
    return data;
  },
};

/* ------------------------------------------------------------------- Agent */

export interface AgentQueryRequest {
  query: string;
  image_ids: string[];
  background?: boolean;
}

export const agentApi = {
  async query(payload: AgentQueryRequest): Promise<AgentQueryResponse> {
    const { data } = await apiClient.post<AgentQueryResponse>("/agent/query", payload);
    return data;
  },
  async executionStatus(executionId: string): Promise<ExecutionStatusRead> {
    const { data } = await apiClient.get<ExecutionStatusRead>(
      `/executions/${encodeURIComponent(executionId)}`,
    );
    return data;
  },
  async trace(executionId: string): Promise<ExecutionTraceRead> {
    const { data } = await apiClient.get<ExecutionTraceRead>(
      `/executions/${encodeURIComponent(executionId)}/trace`,
    );
    return data;
  },
};

/* ------------------------------------------------------------------ Models */

export const modelsApi = {
  async list(): Promise<ModelInfo[]> {
    const { data } = await apiClient.get<ModelInfo[]>("/models");
    return data;
  },
  async status(): Promise<ModelStatusResponse> {
    const { data } = await apiClient.get<ModelStatusResponse>("/models/status");
    return data;
  },
  async get(modelId: string): Promise<ModelInfo> {
    const { data } = await apiClient.get<ModelInfo>(`/models/${encodeURIComponent(modelId)}`);
    return data;
  },
  async load(modelId: string): Promise<{ model: string; status: string; loaded: boolean }> {
    const { data } = await apiClient.post(`/models/${encodeURIComponent(modelId)}/load`);
    return data;
  },
  async unload(modelId: string): Promise<{ model: string; unloaded: boolean }> {
    const { data } = await apiClient.post(`/models/${encodeURIComponent(modelId)}/unload`);
    return data;
  },
};

/* -------------------------------------------------------------- Evaluation */

export const evaluationApi = {
  async datasets(): Promise<EvaluationDataset[]> {
    const { data } = await apiClient.get<EvaluationDataset[]>("/evaluation/datasets");
    return data;
  },
  async run(payload: {
    dataset: string;
    model_name: string;
    split?: string;
    limit?: number | null;
  }): Promise<EvaluationRunResult> {
    const { data } = await apiClient.post<EvaluationRunResult>("/evaluation/run", payload);
    return data;
  },
  async results(params?: {
    dataset?: string;
    model_name?: string;
    limit?: number;
  }): Promise<EvaluationResultRead[]> {
    const { data } = await apiClient.get<EvaluationResultRead[]>("/evaluation/results", { params });
    return data;
  },
  async result(evaluationId: string): Promise<EvaluationResultRead> {
    const { data } = await apiClient.get<EvaluationResultRead>(
      `/evaluation/results/${encodeURIComponent(evaluationId)}`,
    );
    return data;
  },
};

/* ----------------------------------------------------------------- History */

export const historyApi = {
  async list(params?: {
    task_type?: string;
    status?: string;
    limit?: number;
    offset?: number;
  }): Promise<HistoryList> {
    const { data } = await apiClient.get<HistoryList>("/history", { params });
    return data;
  },
  async get(analysisId: string): Promise<AnalysisRead> {
    const { data } = await apiClient.get<AnalysisRead>(
      `/history/${encodeURIComponent(analysisId)}`,
    );
    return data;
  },
};

/* ----------------------------------------------------------------- Reports */

export const reportsApi = {
  async generate(analysisId: string, format: "PDF" | "JSON" = "PDF"): Promise<ReportRead> {
    const { data } = await apiClient.post<ReportRead>("/reports/generate", {
      analysis_id: analysisId,
      format,
    });
    return data;
  },
  async list(analysisId: string): Promise<ReportRead[]> {
    const { data } = await apiClient.get<ReportRead[]>("/reports", {
      params: { analysis_id: analysisId },
    });
    return data;
  },
};

/* -------------------------------------------------------------------- Auth */

export const authApi = {
  async login(username: string, password: string): Promise<TokenResponse> {
    const { data } = await apiClient.post<TokenResponse>("/auth/login", {
      username,
      password,
    });
    return data;
  },
  async register(username: string, email: string, password: string): Promise<TokenResponse> {
    const { data } = await apiClient.post<TokenResponse>("/auth/register", {
      username,
      email,
      password,
    });
    return data;
  },
};
