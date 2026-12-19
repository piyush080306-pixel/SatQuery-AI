import { CheckCircle2, Database, FileWarning } from "lucide-react";
import type { EvaluationDataset } from "../../types/api";
import { Badge } from "../common/Badge";
import { cn } from "../../utils/cn";

interface DatasetCardProps {
  dataset: EvaluationDataset;
  selected: boolean;
  onSelect: () => void;
}

export function DatasetCard({ dataset, selected, onSelect }: DatasetCardProps) {
  return (
    <button
      onClick={onSelect}
      className={cn(
        "w-full rounded-xl border p-3 text-left transition",
        selected
          ? "border-cyan-signal/50 bg-cyan-signal/[0.08]"
          : "border-ink-500/15 bg-white/[0.02] hover:border-ink-400/30 hover:bg-white/[0.04]",
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-2">
          <Database className={cn("size-3.5", selected ? "text-cyan-signal" : "text-ink-400")} />
          <span className="font-mono text-xs text-ink-100">{dataset.name}</span>
        </span>
        {dataset.present ? (
          <Badge tone="success" dot title="Manifest present on disk">
            <CheckCircle2 className="size-3" /> ready
          </Badge>
        ) : (
          <Badge tone="warning" dot title="Manifest not found — evaluation reports UNAVAILABLE">
            <FileWarning className="size-3" /> absent
          </Badge>
        )}
      </div>
      <p className="mt-2 text-[11px] leading-relaxed text-ink-400">{dataset.description}</p>
      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        <span className="rounded border border-ink-500/25 px-1.5 py-0.5 font-mono text-[10px] text-ink-400">
          {dataset.task}
        </span>
        {dataset.official_split ? (
          <span className="rounded border border-emerald-signal/25 px-1.5 py-0.5 font-mono text-[10px] text-emerald-signal/90">
            official split
          </span>
        ) : (
          <span className="rounded border border-amber-tactical/25 px-1.5 py-0.5 font-mono text-[10px] text-amber-tactical/90">
            dev only
          </span>
        )}
        {dataset.metrics.map((metric) => (
          <span
            key={metric}
            className="rounded border border-ink-500/20 px-1.5 py-0.5 font-mono text-[10px] text-ink-500"
          >
            {metric}
          </span>
        ))}
      </div>
    </button>
  );
}
