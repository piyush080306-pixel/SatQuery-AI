/**
 * Axios client for the SatQuery AI backend.
 *
 * All calls are rooted at the versioned API base (`VITE_API_BASE_URL`,
 * default `http://localhost:8000/api/v1`). A request interceptor injects the
 * optional bearer token, a response interceptor normalises backend error
 * envelopes into a typed `ApiError`, and helper builders produce URLs for the
 * read-only artefact / raster-preview endpoints.
 */
import axios, { AxiosError, type AxiosInstance } from "axios";

export const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

export const TOKEN_STORAGE_KEY = "satquery_token";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;

  constructor(message: string, status: number, code: string, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export const apiClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120_000,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (error.response) {
      const data = error.response.data as
        | { error?: { code?: string; message?: string; details?: unknown } }
        | undefined;
      const body = data?.error;
      throw new ApiError(
        body?.message || error.message || "Request failed",
        error.response.status,
        body?.code || `HTTP_${error.response.status}`,
        body?.details,
      );
    }
    if (error.code === "ECONNABORTED") {
      throw new ApiError(
        "The request timed out. The backend may still be processing a long inference job.",
        0,
        "TIMEOUT",
      );
    }
    throw new ApiError(
      "Cannot reach the SatQuery AI backend. Is it running on " + API_BASE_URL + "?",
      0,
      "NETWORK_ERROR",
    );
  },
);

/** Human-readable message for any thrown value. */
export function describeError(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return String(error);
}

/**
 * Build a URL for the read-only artefact endpoint. Backend evidence exposes a
 * server-side `artifact_path` (never an `artifact_url`); this maps it to the
 * streaming endpoint.
 */
export function artifactUrl(path: string | null | undefined): string | null {
  if (!path) return null;
  return `${API_BASE_URL}/artifacts?path=${encodeURIComponent(path)}`;
}

/** Build a URL for the rendered PNG preview of an uploaded raster. */
export function imagePreviewUrl(imageId: string, maxSize = 768): string {
  return `${API_BASE_URL}/images/${encodeURIComponent(imageId)}/preview?max_size=${maxSize}`;
}

/** Build a URL to download a generated report. */
export function reportDownloadUrl(reportId: string): string {
  return `${API_BASE_URL}/reports/${encodeURIComponent(reportId)}`;
}
