import { Gauge, HelpCircle } from "lucide-react";
import { cn } from "../../utils/cn";
import { formatConfidence } from "../../utils/format";

interface ConfidenceMeterProps {
  confidence: number | null;
  basis: string | null;
  className?: string;
}

/**
 * Confidence indicator. When the backend reports `null` (no meaningful
 * calibrated estimate exists) we say so explicitly rather than inventing a
 * number.
 */
export function ConfidenceMeter({ confidence, basis, className }: ConfidenceMeterProps) {
  const known = confidence !== null && confidence !== undefined;
  const pct = known ? Math.max(0, Math.min(1, confidence)) * 100 : 0;

  return (
    <div className={cn("rounded-xl border border-ink-500/20 bg-white/[0.02] p-3", className)}>
      <div className="flex items-center justify-between">
        <span className="inline-flex items-center gap-1.5 text-[11px] uppercase tracking-widest text-ink-400">
          <Gauge className="size-3.5 text-cyan-signal" />
          Model Confidence
        </span>
        {known ? (
          <span className="font-mono text-sm text-ink-100">{formatConfidence(confidence)}</span>
        ) : (
          <span className="inline-flex items-center gap-1 text-[11px] text-amber-tactical">
            <HelpCircle className="size-3.5" />
            not reported
          </span>
        )}
      </div>

      <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-ink-500/20">
        <div
          className={cn(
            "h-full rounded-full transition-all duration-700",
            known ? "bg-gradient-to-r from-cyan-signal to-emerald-signal" : "bg-ink-500/40",
          )}
          style={{ width: known ? `${pct}%` : "100%" }}
        />
      </div>

      <p className="mt-1.5 text-[11px] text-ink-400">
        {known
          ? basis || "Calibrated estimate supplied by the model."
          : "No calibrated confidence is available for this model — the backend never fabricates one."}
      </p>
    </div>
  );
}
