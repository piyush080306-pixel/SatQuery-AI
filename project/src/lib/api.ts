/**
 * SatQuery AI backend client.
 *
 * Every value here comes from the FastAPI backend (`VITE_API_BASE_URL`,
 * default http://localhost:8000). Nothing is fabricated in the browser:
 * analyses are executed by the backend and the results/traces shown in the UI
 * are exactly what the models produced. When a model or checkpoint is missing
 * the backend returns `UNAVAILABLE`, and that is surfaced honestly.
 */
import type {
  AnalysisResult,
  EvidenceKind,
  ExecutionStatus,
  StepStatus,
  TaskType,
} from '@/data/capabilities';

const RAW_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '';
export const API_BASE_URL = (RAW_BASE || 'http://localhost:8000').replace(/\/+$/, '');
const V1 = `${API_BASE_URL}/api/v1`;

/** Error carrying the HTTP status and the backend's structured error body. */
export class ApiError extends Error {
  readonly status: number;
  readonly details: unknown;

  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
  }
}

function messageFromBody(body: unknown): string | null {
  if (!body || typeof body !== 'object') return null;
  const anyBody = body as Record<string, unknown>;

  const err = anyBody.error as Record<string, unknown> | undefined;
  if (err && typeof err.message === 'string') return err.message;

  if (typeof anyBody.detail === 'string') return anyBody.detail;
  if (Array.isArray(anyBody.detail) && anyBody.detail.length > 0) {
    const first = anyBody.detail[0] as Record<string, unknown>;
    if (typeof first.msg === 'string') return first.msg;
  }
  if (typeof anyBody.message === 'string') return anyBody.message;
  return null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${V1}${path}`, init);
  } catch (cause) {
    throw new ApiError(
      `Cannot reach the SatQuery AI backend at ${API_BASE_URL}. ` +
        'Start it with "uvicorn app.main:app --port 8000" and try again.',
      0,
      cause,
    );
  }

  const text = await res.text();
  let body: unknown;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = text;
    }
  }

  if (!res.ok) {
    throw new ApiError(
      messageFromBody(body) ?? `${res.status} ${res.statusText}`,
      res.status,
      body,
    );
  }
  return body as T;
}

function jsonRequest<T>(path: string, method: string, payload: unknown): Promise<T> {
  return request<T>(path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

// --------------------------------------------------------------------------- //
// Public row types (match the backend response shapes)
// --------------------------------------------------------------------------- //

export interface ModelRegistryRow {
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
}

export interface SatelliteImageRow {
  id: string;
  filename: string;
  format: string;
  modality: string;
  width: number | null;
  height: number | null;
  band_count: number | null;
  crs: string | null;
  resolution: number | null;
  acquisition_date: string | null;
  metadata: Record<string, unknown> | null;
  storage_path: string | null;
  uploaded_at: string;
}

export interface AnalysisRow {
  id: string;
  query: string;
  task_type: string;
  status: string;
  input_image_ids: string[];
  selected_models: string[];
  result: Record<string, unknown> | null;
  confidence: number | null;
  warnings: string[];
  errors?: string[];
  processing_duration_ms: number | null;
  created_at: string;
  completed_at: string | null;
}

// --------------------------------------------------------------------------- //
// Internal wire shapes
// --------------------------------------------------------------------------- //

interface BackendTrace {
  execution_id: string;
  task: string;
  steps: {
    tool: string;
    status: string;
    detail?: string | null;
    duration_ms?: number | null;
    warnings?: string[];
  }[];
  selected_models: string[];
  model_versions: Record<string, string>;
  status: string;
  duration_ms: number | null;
  warnings: string[];
  errors: string[];
}

interface BackendResult {
  analysis_id: string | null;
  execution_id: string | null;
  task: string;
  status: string;
  query: string | null;
  answer: string | null;
  model: string | null;
  selected_models: string[];
  model_versions: Record<string, string>;
  confidence: number | null;
  confidence_basis: string | null;
  evidence: { kind: string; label: string; detail?: string | null }[];
  data: Record<string, unknown>;
  warnings: string[];
  errors: string[];
  processing_duration_ms: number | null;
  trace: BackendTrace | null;
}

interface BackendHistory {
  total: number;
  limit: number;
  offset: number;
  items: AnalysisRow[];
}

interface BackendUploadResponse {
  image: SatelliteImageRow;
  validation: {
    valid: boolean;
    format: string;
    modality: string;
    dimensions: { width: number | null; height: number | null };
    bands: number | null;
    crs: string | null;
    resolution: number | null;
    geospatial_metadata_available: boolean;
    warnings: string[];
    errors: string[];
  };
}

// --------------------------------------------------------------------------- //
// Read endpoints
// --------------------------------------------------------------------------- //

export function fetchModels(): Promise<ModelRegistryRow[]> {
  return request<ModelRegistryRow[]>('/models');
}

export function fetchImages(limit = 200): Promise<SatelliteImageRow[]> {
  return request<SatelliteImageRow[]>(`/images?limit=${limit}`);
}

export async function fetchRecentAnalyses(limit = 12): Promise<AnalysisRow[]> {
  const data = await request<BackendHistory>(`/history?limit=${limit}`);
  return data.items ?? [];
}

export async function fetchHealth(): Promise<Record<string, unknown>> {
  return request<Record<string, unknown>>('/health');
}

// --------------------------------------------------------------------------- //
// Upload
// --------------------------------------------------------------------------- //

export interface UploadResult {
  image: SatelliteImageRow;
  validation: BackendUploadResponse['validation'];
}

/**
 * Upload a raster. GeoTIFF/TIFF work directly; PNG/JPEG require
 * `benchmarkMode` (the backend only accepts non-geospatial imagery in
 * benchmark mode).
 */
export function uploadImage(
  file: File,
  opts: { modality?: string; benchmarkMode?: boolean } = {},
): Promise<UploadResult> {
  const form = new FormData();
  form.append('file', file);
  form.append('benchmark_mode', String(opts.benchmarkMode ?? false));
  if (opts.modality && opts.modality !== 'AUTO') form.append('modality', opts.modality);
  return request<UploadResult>('/images/upload', { method: 'POST', body: form });
}

// --------------------------------------------------------------------------- //
// Analysis
// --------------------------------------------------------------------------- //

function mapStatus(value: string): ExecutionStatus {
  const allowed: ExecutionStatus[] = ['COMPLETED', 'RUNNING', 'UNAVAILABLE', 'FAILED'];
  return (allowed as string[]).includes(value) ? (value as ExecutionStatus) : 'FAILED';
}

function mapStepStatus(value: string): StepStatus {
  const allowed: StepStatus[] = [
    'COMPLETED',
    'RUNNING',
    'SKIPPED',
    'UNAVAILABLE',
    'FAILED',
    'PENDING',
  ];
  return (allowed as string[]).includes(value) ? (value as StepStatus) : 'COMPLETED';
}

function fallbackAnswer(r: BackendResult): string {
  if (r.answer) return r.answer;
  if (r.status === 'UNAVAILABLE') {
    return `This capability is currently unavailable — ${r.warnings[0] ?? 'no model checkpoint is present.'}`;
  }
  if (r.status === 'FAILED') {
    return `The workflow could not complete — ${r.errors[0] ?? 'see details below.'}`;
  }
  return 'The model returned no answer text.';
}

function mapResult(r: BackendResult): AnalysisResult {
  const steps = (r.trace?.steps ?? []).map((s) => ({
    tool: s.tool,
    status: mapStepStatus(s.status),
    durationMs: Math.round(s.duration_ms ?? 0),
    detail: s.detail ?? '',
  }));

  return {
    task: r.task as TaskType,
    answer: fallbackAnswer(r),
    model: r.model ?? (r.selected_models ?? []).join(' · '),
    confidence: r.confidence,
    confidenceBasis: r.confidence_basis,
    evidence: (r.evidence ?? []).map((e) => ({
      kind: e.kind as EvidenceKind,
      label: e.label,
      detail: e.detail ?? '',
    })),
    executionStatus: mapStatus(r.status),
    warnings: r.warnings ?? [],
    errors: r.errors ?? [],
    analysisId: r.analysis_id,
    trace: {
      executionId: r.trace?.execution_id ?? r.execution_id ?? '',
      task: r.task as TaskType,
      steps,
      selectedModels: r.selected_models ?? [],
      status: mapStatus(r.status),
      durationMs: Math.round(r.trace?.duration_ms ?? r.processing_duration_ms ?? 0),
      warnings: r.trace?.warnings ?? [],
    },
  };
}

/**
 * Run the agentic controller for a natural-language query over the given
 * images. The backend classifies the task, selects models, executes the
 * workflow and persists the analysis — this returns the real result.
 */
export async function runAgentQuery(
  query: string,
  imageIds: string[],
): Promise<AnalysisResult> {
  const data = await jsonRequest<{ job: unknown; result: BackendResult | null }>(
    '/agent/query',
    'POST',
    { query, image_ids: imageIds, background: false },
  );
  if (!data.result) {
    throw new ApiError(
      'The backend queued the query as a background job but returned no inline result.',
      202,
      data,
    );
  }
  return mapResult(data.result);
}

// --------------------------------------------------------------------------- //
// Reports
// --------------------------------------------------------------------------- //

export async function generateReport(
  analysisId: string,
  format: 'PDF' | 'JSON' = 'PDF',
): Promise<string> {
  const report = await jsonRequest<{ id: string }>('/reports/generate', 'POST', {
    analysis_id: analysisId,
    format,
  });
  return report.id;
}

export function reportDownloadUrl(reportId: string): string {
  return `${V1}/reports/${reportId}`;
}
