/**
 * TypeScript mirrors of the SatQuery AI backend Pydantic schemas
 * (`app/database/schemas.py`). Keep these in sync with the API contract.
 */

export type TaskType =
  | "SINGLE_IMAGE_VQA"
  | "IMAGE_CAPTIONING"
  | "TEXT_GROUNDED_DETECTION"
  | "BI_TEMPORAL_CHANGE"
  | "OPTICAL_SAR_FUSION"
  | "AGENTIC_QUERY";

export type Modality = "OPTICAL" | "MULTISPECTRAL" | "SAR" | "UNKNOWN";

export type ExecutionStatus =
  | "COMPLETED"
  | "FAILED"
  | "UNAVAILABLE"
  | "SKIPPED"
  | "RUNNING"
  | "PENDING";

/* ------------------------------------------------------------------ Health */

export interface HealthResponse {
  status: "ok" | "degraded";
  app: string;
  version: string;
  environment: string;
  database: Record<string, unknown>;
  redis: Record<string, unknown>;
  gpu: Record<string, unknown>;
  models: Record<string, unknown>;
  timestamp: string;
}

/* ------------------------------------------------------------------ Images */

export interface Dimensions {
  width: number | null;
  height: number | null;
}

export interface ValidationInfo {
  valid: boolean;
  format: string;
  modality: Modality;
  dimensions: Dimensions;
  bands: number | null;
  crs: string | null;
  resolution: number | null;
  geospatial_metadata_available: boolean;
  warnings: string[];
  errors: string[];
}

export interface ImageRead {
  id: string;
  filename: string;
  format: string;
  modality: Modality;
  width: number | null;
  height: number | null;
  band_count: number | null;
  crs: string | null;
  resolution: number | null;
  acquisition_date: string | null;
  bounding_geometry: string | null;
  metadata: Record<string, unknown> | null;
  storage_path: string | null;
  checksum: string | null;
  size_bytes: number | null;
  uploaded_at: string;
}

export interface ImageUploadResponse {
  image: ImageRead;
  validation: ValidationInfo;
}

export interface ImagePairUploadResponse {
  images: ImageRead[];
  pair_compatibility: Record<string, unknown>;
}

/* ---------------------------------------------------------------- Analysis */

export type EvidenceKind =
  | "text"
  | "bbox"
  | "mask"
  | "change_map"
  | "image"
  | "geojson"
  | "metric";

export interface EvidenceItem {
  kind: EvidenceKind;
  label: string;
  detail: string | null;
  value: unknown;
  artifact_path: string | null;
  artifact_url: string | null;
}

export interface ExecutionStep {
  tool: string;
  status: ExecutionStatus;
  detail: string | null;
  duration_ms: number | null;
  started_at: string | null;
  warnings: string[];
}

export interface ExecutionTraceRead {
  execution_id: string;
  task: TaskType | string;
  steps: ExecutionStep[];
  selected_models: string[];
  model_versions: Record<string, string>;
  status: ExecutionStatus;
  duration_ms: number | null;
  warnings: string[];
  errors: string[];
}

export interface AnalysisResult {
  analysis_id: string | null;
  execution_id: string | null;
  task: TaskType | string;
  status: ExecutionStatus;
  query: string | null;
  answer: string | null;
  model: string | null;
  selected_models: string[];
  model_versions: Record<string, string>;
  confidence: number | null;
  confidence_basis: string | null;
  evidence: EvidenceItem[];
  data: Record<string, unknown>;
  warnings: string[];
  errors: string[];
  processing_duration_ms: number | null;
  trace: ExecutionTraceRead | null;
}

export interface AnalysisRead {
  id: string;
  query: string;
  task_type: string;
  status: string;
  input_image_ids: string[];
  selected_models: string[];
  result: Record<string, unknown> | null;
  confidence: number | null;
  warnings: string[];
  errors: string[];
  processing_duration_ms: number | null;
  execution_id: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface HistoryList {
  total: number;
  limit: number;
  offset: number;
  items: AnalysisRead[];
}

export interface JobRead {
  id: string;
  analysis_id: string | null;
  status: string;
  job_type: string;
  progress: number;
  message: string | null;
  created_at: string;
  updated_at: string;
}

export interface AgentQueryResponse {
  job: JobRead | null;
  result: AnalysisResult | null;
}

export interface ExecutionStatusRead {
  execution_id: string;
  analysis_id: string;
  status: string;
  task_type: string;
  processing_duration_ms: number | null;
  created_at: string;
  completed_at: string | null;
}

/* ------------------------------------------------------------------ Models */

export interface ModelInfo {
  id: string;
  model_name: string;
  model_type: string;
  model_version: string;
  checkpoint_path: string | null;
  supported_modalities: string[];
  supported_tasks: string[];
  availability_status: string;
  device: string;
  description: string | null;
  provenance: Record<string, unknown> | null;
  loaded: boolean;
  load_error: string | null;
}

export interface ModelRuntimeMetadata {
  model_name: string;
  model_version: string;
  model_type: string;
  supported_modalities: string[];
  supported_tasks: string[];
  checkpoint_path: string | null;
  device: string;
  description: string | null;
  provenance: Record<string, unknown> | null;
  license: string | null;
  status: string;
  loaded: boolean;
  load_error: string | null;
  inference_count: number;
}

export interface DeviceInfo {
  torch_available?: boolean;
  torch_version?: string;
  cuda_available?: boolean;
  mps_available?: boolean;
  device_count?: number;
  devices?: { index: number; name: string; memory_gb: number }[];
  resolved_device: string;
  error?: string;
}

export interface ModelStatusResponse {
  device: DeviceInfo;
  total: number;
  available: number;
  unavailable: number;
  loaded: number;
  models: ModelRuntimeMetadata[];
}

/* -------------------------------------------------------------- Evaluation */

export interface EvaluationDataset {
  name: string;
  task: string;
  description: string;
  manifest: string;
  present: boolean;
  official_split: boolean;
  metrics: string[];
}

export interface EvaluationRunResult {
  status: "COMPLETED" | "UNAVAILABLE" | string;
  reason?: string;
  dataset: string;
  model: string;
  split?: string;
  official_split?: boolean;
  num_samples?: number;
  metrics?: Record<string, unknown>;
  checkpoint?: string | null;
  model_version?: string;
}

export interface EvaluationResultRead {
  id: string;
  dataset_name: string;
  model_name: string;
  metric_name: string;
  metric_value: number | null;
  split_name: string;
  details: Record<string, unknown> | null;
  evaluation_date: string;
}

/* ----------------------------------------------------------------- Reports */

export interface ReportRead {
  id: string;
  analysis_id: string;
  report_path: string | null;
  report_format: string;
  generated_at: string;
}

/* ------------------------------------------------------------------- Auth */

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
}

/* -------------------------------------------------------------- API errors */

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details?: unknown;
  };
}
