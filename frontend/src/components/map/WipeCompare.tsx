import { useCallback, useRef, useState } from "react";
import { MoveHorizontal } from "lucide-react";
import { cn } from "../../utils/cn";
import { useImageProbe } from "../../hooks/useImageProbe";

interface WipeCompareProps {
  beforeUrl: string | null;
  afterUrl: string | null;
  beforeLabel?: string;
  afterLabel?: string;
  className?: string;
}

/**
 * Curtain slider comparing two observations pixel-for-pixel. Pure CSS clip —
 * no external library — so it stays smooth while dragging.
 */
export function WipeCompare({
  beforeUrl,
  afterUrl,
  beforeLabel = "Observation A",
  afterLabel = "Observation B",
  className,
}: WipeCompareProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [position, setPosition] = useState(50);
  const before = useImageProbe(beforeUrl);
  const after = useImageProbe(afterUrl);

  const updateFromClientX = useCallback((clientX: number) => {
    const rect = containerRef.current?.getBoundingClientRect();
    if (!rect || rect.width === 0) return;
    const ratio = ((clientX - rect.left) / rect.width) * 100;
    setPosition(Math.min(100, Math.max(0, ratio)));
  }, []);

  const onPointerMove = (event: React.PointerEvent<HTMLDivElement>) => {
    if (event.buttons !== 1) return;
    updateFromClientX(event.clientX);
  };

  return (
    <div
      ref={containerRef}
      onPointerDown={(e) => {
        e.currentTarget.setPointerCapture(e.pointerId);
        updateFromClientX(e.clientX);
      }}
      onPointerMove={onPointerMove}
      className={cn(
        "relative select-none overflow-hidden rounded-xl border border-ink-500/20 bg-[#060a14]",
        className,
      )}
    >
      {/* After (base) */}
      <div className="absolute inset-0 grid place-items-center">
        {afterUrl && after.status !== "error" ? (
          <img
            src={afterUrl}
            alt={afterLabel}
            draggable={false}
            className="h-full w-full object-contain"
          />
        ) : (
          <span className="text-xs text-ink-500">Observation B unavailable</span>
        )}
      </div>

      {/* Before (clipped to the left of the divider) */}
      <div
        className="absolute inset-0 grid place-items-center"
        style={{ clipPath: `inset(0 ${100 - position}% 0 0)` }}
      >
        {beforeUrl && before.status !== "error" ? (
          <img
            src={beforeUrl}
            alt={beforeLabel}
            draggable={false}
            className="h-full w-full object-contain"
          />
        ) : (
          <span className="text-xs text-ink-500">Observation A unavailable</span>
        )}
      </div>

      {/* Divider + handle */}
      <div
        className="pointer-events-none absolute inset-y-0 z-10 w-px bg-cyan-signal/80 shadow-glow-cyan"
        style={{ left: `${position}%` }}
      />
      <button
        type="button"
        aria-label="Drag to compare"
        className="absolute top-1/2 z-20 grid size-9 -translate-x-1/2 -translate-y-1/2 cursor-ew-resize place-items-center rounded-full border border-cyan-signal/50 bg-obsidian/90 text-cyan-signal backdrop-blur transition hover:scale-105"
        style={{ left: `${position}%` }}
      >
        <MoveHorizontal className="size-4" />
      </button>

      <span className="pointer-events-none absolute left-3 top-3 z-10 rounded-md border border-cyan-signal/30 bg-obsidian/80 px-2 py-0.5 font-mono text-[10px] uppercase tracking-widest text-cyan-signal backdrop-blur">
        {beforeLabel}
      </span>
      <span className="pointer-events-none absolute right-3 top-3 z-10 rounded-md border border-amber-tactical/30 bg-obsidian/80 px-2 py-0.5 font-mono text-[10px] uppercase tracking-widest text-amber-tactical backdrop-blur">
        {afterLabel}
      </span>
    </div>
  );
}
