/**
 * Presentation metadata for backend enums. Centralised so that the honest
 * status vocabulary (COMPLETED / UNAVAILABLE / FAILED / …) renders
 * consistently everywhere and is never softened into a fake success.
 */
import type { Modality, TaskType } from "../types/api";

export type Tone = "success" | "warning" | "danger" | "info" | "neutral";

export interface StatusMeta {
  label: string;
  tone: Tone;
  hint: string;
}

export const EXECUTION_STATUS_META: Record<string, StatusMeta> = {
  COMPLETED: { label: "Completed", tone: "success", hint: "Tool executed and returned output." },
  RUNNING: { label: "Running", tone: "info", hint: "Tool is currently executing." },
  PENDING: { label: "Pending", tone: "neutral", hint: "Queued for execution." },
  SKIPPED: { label: "Skipped", tone: "neutral", hint: "Tool was not required for this workflow." },
  UNAVAILABLE: {
    label: "Unavailable",
    tone: "warning",
    hint: "Required model or data was not available — no output was fabricated.",
  },
  FAILED: { label: "Failed", tone: "danger", hint: "Tool raised an error during execution." },
};

export function executionStatusMeta(status: string | null | undefined): StatusMeta {
  if (!status) return { label: "Unknown", tone: "neutral", hint: "No status reported." };
  return (
    EXECUTION_STATUS_META[status] ?? {
      label: status,
      tone: "neutral",
      hint: "Unrecognised status.",
    }
  );
}

/** Model availability is a distinct vocabulary from execution status. */
export function modelAvailabilityMeta(
  availability: string | null | undefined,
  loaded: boolean,
): StatusMeta {
  const value = (availability || "").toUpperCase();
  if (loaded) {
    return { label: "Ready", tone: "success", hint: "Checkpoint loaded in memory / device." };
  }
  if (value === "AVAILABLE") {
    return {
      label: "Offline",
      tone: "info",
      hint: "Checkpoint present but not currently loaded — lazy-loads on first use.",
    };
  }
  if (value === "UNAVAILABLE") {
    return {
      label: "Unavailable",
      tone: "warning",
      hint: "No usable checkpoint — the workflow reports UNAVAILABLE rather than simulating output.",
    };
  }
  return { label: value || "Unknown", tone: "neutral", hint: "Unrecognised availability state." };
}

export const MODALITY_META: Record<Modality, StatusMeta> = {
  OPTICAL: { label: "Optical", tone: "info", hint: "Visible / near-infrared optical imagery." },
  MULTISPECTRAL: {
    label: "Multispectral",
    tone: "info",
    hint: "Multi-band optical imagery beyond RGB.",
  },
  SAR: { label: "SAR", tone: "warning", hint: "Synthetic Aperture Radar backscatter." },
  UNKNOWN: { label: "Unknown", tone: "neutral", hint: "Modality could not be determined." },
};

export function modalityMeta(modality: string | null | undefined): StatusMeta {
  if (!modality) return MODALITY_META.UNKNOWN;
  return MODALITY_META[modality as Modality] ?? { label: modality, tone: "neutral", hint: "" };
}

export const TASK_META: Record<string, { label: string; short: string; description: string }> = {
  SINGLE_IMAGE_VQA: {
    label: "Visual Question Answering",
    short: "VQA",
    description: "Answer a factual question about a single observation.",
  },
  IMAGE_CAPTIONING: {
    label: "Image Captioning",
    short: "Caption",
    description: "Describe the scene and its land cover.",
  },
  TEXT_GROUNDED_DETECTION: {
    label: "Text-Grounded Detection",
    short: "Grounding",
    description: "Locate objects referenced by a text query.",
  },
  BI_TEMPORAL_CHANGE: {
    label: "Bi-Temporal Change",
    short: "Change",
    description: "Compare two observations and map pixel-level change.",
  },
  OPTICAL_SAR_FUSION: {
    label: "Optical–SAR Fusion",
    short: "Fusion",
    description: "Joint cross-modal analysis of optical + SAR imagery.",
  },
  AGENTIC_QUERY: {
    label: "Agentic Query",
    short: "Agent",
    description: "Controller-selected workflow for a natural-language request.",
  },
};

export function taskMeta(task: TaskType | string | null | undefined) {
  if (!task) return { label: "Unknown task", short: "—", description: "" };
  return (
    TASK_META[task] ?? { label: String(task), short: String(task), description: "" }
  );
}

export const TONE_CLASSES: Record<Tone, string> = {
  success: "text-emerald-signal border-emerald-signal/40 bg-emerald-signal/10",
  warning: "text-amber-tactical border-amber-tactical/40 bg-amber-tactical/10",
  danger: "text-rose-alert border-rose-alert/40 bg-rose-alert/10",
  info: "text-cyan-signal border-cyan-signal/40 bg-cyan-signal/10",
  neutral: "text-ink-300 border-ink-500/40 bg-ink-500/10",
};

export const TONE_DOT: Record<Tone, string> = {
  success: "bg-emerald-signal",
  warning: "bg-amber-tactical",
  danger: "bg-rose-alert",
  info: "bg-cyan-signal",
  neutral: "bg-ink-400",
};
