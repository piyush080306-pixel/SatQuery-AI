import { useState } from "react";
import { FileJson, Image as ImageIcon, Layers, ScanSearch, Tag } from "lucide-react";
import type { EvidenceItem } from "../../types/api";
import { artifactUrl } from "../../services/api";
import { cn } from "../../utils/cn";
import { formatNumber } from "../../utils/format";

const KIND_ICON: Record<string, typeof ImageIcon> = {
  image: ImageIcon,
  change_map: Layers,
  mask: Layers,
  bbox: ScanSearch,
  metric: Tag,
  text: FileJson,
  geojson: FileJson,
};

interface EvidenceCardProps {
  item: EvidenceItem;
  index: number;
}

function MetricValue({ value }: { value: unknown }) {
  if (value === null || value === undefined) return <span className="text-ink-500">—</span>;
  if (typeof value === "number") return <span className="font-mono">{formatNumber(value)}</span>;
  if (typeof value === "object") {
    return (
      <pre className="max-h-40 overflow-auto rounded-md bg-obsidian/60 p-2 font-mono text-[10px] text-ink-300">
        {JSON.stringify(value, null, 2)}
      </pre>
    );
  }
  return <span className="font-mono">{String(value)}</span>;
}

function EvidenceCard({ item, index }: EvidenceCardProps) {
  const [expanded, setExpanded] = useState(false);
  const url = item.artifact_url ?? artifactUrl(item.artifact_path);
  const Icon = KIND_ICON[item.kind] ?? FileJson;
  const isVisual = item.kind === "image" || item.kind === "change_map" || item.kind === "mask";

  return (
    <div className="overflow-hidden rounded-xl border border-ink-500/20 bg-white/[0.02]">
      <div className="flex items-center justify-between gap-2 border-b border-ink-500/15 px-3 py-2">
        <div className="flex min-w-0 items-center gap-2">
          <Icon className="size-3.5 shrink-0 text-cyan-signal" />
          <span className="truncate text-xs font-medium text-ink-100">{item.label}</span>
          <span className="rounded border border-ink-500/25 px-1.5 py-0.5 font-mono text-[10px] uppercase text-ink-400">
            {item.kind}
          </span>
        </div>
        {item.detail && (
          <span className="hidden shrink-0 text-[10px] text-ink-400 sm:inline">{item.detail}</span>
        )}
      </div>

      <div className="p-3">
        {isVisual && url ? (
          <a href={url} target="_blank" rel="noreferrer" className="block">
            <img
              src={url}
              alt={item.label}
              loading="lazy"
              className="max-h-72 w-full rounded-lg border border-ink-500/20 bg-[#060a14] object-contain"
            />
          </a>
        ) : item.value !== null && item.value !== undefined ? (
          <>
            <div className={cn("text-xs text-ink-200", expanded && "hidden")}>
              <MetricValue value={expanded ? null : item.value} />
            </div>
            {expanded && (
              <pre className="max-h-72 overflow-auto rounded-md bg-obsidian/60 p-2 font-mono text-[10px] text-ink-300">
                {JSON.stringify(item.value, null, 2)}
              </pre>
            )}
            <button
              onClick={() => setExpanded((v) => !v)}
              className="mt-2 text-[11px] text-cyan-signal hover:underline"
            >
              {expanded ? "Collapse" : "Inspect raw value"}
            </button>
          </>
        ) : (
          <p className="text-xs text-ink-500">No value or artefact recorded.</p>
        )}

        {item.artifact_path && (
          <p className="mt-2 truncate font-mono text-[10px] text-ink-600" title={item.artifact_path}>
            {item.artifact_path}
          </p>
        )}
      </div>
      <span className="hidden">{index}</span>
    </div>
  );
}

export function EvidencePane({ evidence }: { evidence: EvidenceItem[] }) {
  if (evidence.length === 0) {
    return (
      <p className="px-1 py-3 text-xs text-ink-500">
        No visual or structured evidence was produced for this result.
      </p>
    );
  }
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {evidence.map((item, index) => (
        <EvidenceCard key={`${item.label}-${index}`} item={item} index={index} />
      ))}
    </div>
  );
}
