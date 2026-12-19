import { Layers, Satellite, Trash2 } from "lucide-react";
import { cn } from "../../utils/cn";
import { Badge } from "../common/Badge";
import { modalityMeta } from "../../utils/status";
import { formatBytes } from "../../utils/format";
import type { SessionImage } from "../../store/consoleStore";

interface ImageLibraryProps {
  images: SessionImage[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onRemove: (id: string) => void;
  className?: string;
}

/** Session-scoped list of ingested observations with modality badges. */
export function ImageLibrary({
  images,
  activeId,
  onSelect,
  onRemove,
  className,
}: ImageLibraryProps) {
  if (images.length === 0) {
    return (
      <div className={cn("flex items-center gap-2 px-1 py-3 text-xs text-ink-500", className)}>
        <Layers className="size-3.5" />
        No observations ingested yet.
      </div>
    );
  }

  return (
    <ul className={cn("space-y-1.5", className)}>
      {images.map((image) => {
        const meta = modalityMeta(image.modality);
        const active = image.id === activeId;
        return (
          <li key={image.id}>
            <div
              onClick={() => onSelect(image.id)}
              className={cn(
                "group flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-2 transition",
                active
                  ? "border-cyan-signal/40 bg-cyan-signal/[0.08]"
                  : "border-ink-500/15 bg-white/[0.02] hover:border-ink-400/30 hover:bg-white/[0.05]",
              )}
            >
              <span
                className={cn(
                  "grid size-8 shrink-0 place-items-center rounded-md border",
                  active
                    ? "border-cyan-signal/40 bg-cyan-signal/10 text-cyan-signal"
                    : "border-ink-500/20 bg-white/[0.03] text-ink-400",
                )}
              >
                <Satellite className="size-4" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-medium text-ink-100">{image.filename}</p>
                <p className="truncate text-[10px] text-ink-400">
                  {image.width ?? "?"}×{image.height ?? "?"} · {image.band_count ?? "?"} bands ·{" "}
                  {formatBytes(image.size_bytes)}
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                <Badge tone={meta.tone} title={meta.hint}>
                  {meta.label}
                </Badge>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onRemove(image.id);
                  }}
                  title="Remove from session"
                  className="text-ink-500 opacity-0 transition hover:text-rose-alert group-hover:opacity-100"
                >
                  <Trash2 className="size-3.5" />
                </button>
              </div>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
