import { motion } from "framer-motion";
import { FileDown, Info, ScanSearch, ShieldAlert, Sparkles, TriangleAlert } from "lucide-react";
import type { AnalysisResult } from "../../types/api";
import { executionStatusMeta, taskMeta } from "../../utils/status";
import { Badge } from "../common/Badge";
import { Button } from "../common/Button";
import { Notice } from "../common/Notice";
import { ConfidenceMeter } from "./ConfidenceMeter";
import { EvidencePane } from "./EvidencePane";
import { formatDuration } from "../../utils/format";

function summariseData(data: Record<string, unknown>): { key: string; value: string }[] {
  const out: { key: string; value: string }[] = [];
  for (const [key, value] of Object.entries(data)) {
    if (value === null || value === undefined) continue;
    if (typeof value === "object") continue; // masks/heatmaps are surfaced as evidence
    if (typeof value === "boolean") {
      out.push({ key, value: value ? "yes" : "no" });
    } else if (typeof value === "number") {
      out.push({ key, value: value.toLocaleString(undefined, { maximumFractionDigits: 4 }) });
    } else if (typeof value === "string" && value.length <= 120) {
      out.push({ key, value });
    }
  }
  return out;
}

interface ResultPanelProps {
  result: AnalysisResult | null;
  onGenerateReport?: () => void;
  generatingReport?: boolean;
}

export function ResultPanel({ result, onGenerateReport, generatingReport }: ResultPanelProps) {
  if (!result) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-3 px-6 py-12 text-center">
        <span className="grid size-12 place-items-center rounded-2xl border border-cyan-signal/25 bg-cyan-signal/[0.07] text-cyan-signal">
          <Sparkles className="size-6" />
        </span>
        <div>
          <p className="text-sm font-medium text-ink-200">Awaiting analysis</p>
          <p className="mt-1 max-w-md text-xs text-ink-400">
            Ingest observations, compose a query, then run the agent. The grounded answer,
            evidence and calibrated confidence will appear here.
          </p>
        </div>
      </div>
    );
  }

  const statusMeta = executionStatusMeta(result.status);
  const task = taskMeta(result.task);
  const dataSummary = summariseData(result.data);
  const unavailable = result.status === "UNAVAILABLE";
  const failed = result.status === "FAILED";

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="space-y-4"
    >
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={statusMeta.tone} dot title={statusMeta.hint}>
          {statusMeta.label}
        </Badge>
        <Badge tone="info">{task.label}</Badge>
        {result.model && <Badge tone="neutral">{result.model}</Badge>}
        {result.processing_duration_ms !== null && (
          <span className="text-[11px] text-ink-500">
            {formatDuration(result.processing_duration_ms)}
          </span>
        )}
      </div>

      {unavailable && (
        <Notice tone="warning" title="Model unavailable — no output fabricated">
          <p>
            The workflow could not be executed because a required specialist model or checkpoint is
            not available on this deployment. SatQuery AI reports this honestly instead of returning
            a simulated prediction.
          </p>
        </Notice>
      )}

      {failed && (
        <Notice tone="error" title="Execution failed">
          <p>{(result.errors[0] as string) || "The analysis pipeline raised an error."}</p>
        </Notice>
      )}

      <div className="rounded-xl border border-ink-500/20 bg-white/[0.02] p-4">
        <div className="mb-2 flex items-center gap-2 text-[11px] uppercase tracking-widest text-ink-400">
          <Info className="size-3.5 text-cyan-signal" />
          Grounded answer
        </div>
        {result.answer ? (
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-ink-100">{result.answer}</p>
        ) : (
          <p className="text-sm italic text-ink-500">
            No answer text was produced for this result.
          </p>
        )}
        {result.query && (
          <p className="mt-3 border-t border-ink-500/15 pt-2 text-[11px] text-ink-400">
            <span className="uppercase tracking-widest text-ink-500">Query · </span>
            {result.query}
          </p>
        )}
      </div>

      <ConfidenceMeter confidence={result.confidence} basis={result.confidence_basis} />

      {dataSummary.length > 0 && (
        <div className="rounded-xl border border-ink-500/20 bg-white/[0.02] p-4">
          <div className="mb-2 flex items-center gap-2 text-[11px] uppercase tracking-widest text-ink-400">
            <ScanSearch className="size-3.5 text-cyan-signal" />
            Structured output
          </div>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-3">
            {dataSummary.map((row) => (
              <div key={row.key} className="min-w-0">
                <dt className="truncate font-mono text-[10px] uppercase tracking-wide text-ink-500">
                  {row.key}
                </dt>
                <dd className="truncate text-xs text-ink-200">{row.value}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      <div>
        <div className="mb-2 flex items-center gap-2 text-[11px] uppercase tracking-widest text-ink-400">
          <ScanSearch className="size-3.5 text-cyan-signal" />
          Evidence
        </div>
        <EvidencePane evidence={result.evidence} />
      </div>

      {(result.warnings.length > 0 || result.errors.length > 0) && (
        <div className="space-y-2">
          {result.warnings.map((warning, index) => (
            <Notice key={`w-${index}`} tone="warning">
              <p>{warning}</p>
            </Notice>
          ))}
          {result.errors.map((error, index) => (
            <Notice key={`e-${index}`} tone="error">
              <p>{error}</p>
            </Notice>
          ))}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-ink-500/15 pt-3">
        <span className="inline-flex items-center gap-1.5 text-[11px] text-ink-500">
          {result.analysis_id ? (
            <>
              <ShieldAlert className="size-3.5" />
              analysis {result.analysis_id.slice(0, 12)}
            </>
          ) : (
            <>
              <TriangleAlert className="size-3.5" />
              analysis not persisted
            </>
          )}
        </span>
        {onGenerateReport && (
          <Button
            variant="secondary"
            size="sm"
            icon={<FileDown className="size-3.5" />}
            loading={generatingReport}
            disabled={!result.analysis_id}
            onClick={onGenerateReport}
          >
            Generate PDF report
          </Button>
        )}
      </div>
    </motion.div>
  );
}
