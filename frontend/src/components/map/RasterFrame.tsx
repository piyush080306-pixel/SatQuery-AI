import { ImageOff, Loader2 } from "lucide-react";
import { cn } from "../../utils/cn";
import { useImageProbe } from "../../hooks/useImageProbe";
import { RasterMap, type PixelBox, type RasterMapHandle } from "./RasterMap";
import { forwardRef } from "react";

interface RasterFrameProps {
  imageUrl: string | null;
  width: number;
  height: number;
  label?: string;
  caption?: string;
  overlayUrl?: string | null;
  overlayOpacity?: number;
  boxes?: PixelBox[];
  interactive?: boolean;
  className?: string;
  onViewportChange?: (map: import("leaflet").Map) => void;
  footer?: React.ReactNode;
}

/** Bordered canvas frame with honest loading / error fallbacks. */
export const RasterFrame = forwardRef<RasterMapHandle, RasterFrameProps>(function RasterFrame(
  {
    imageUrl,
    width,
    height,
    label,
    caption,
    overlayUrl,
    overlayOpacity,
    boxes,
    interactive = true,
    className,
    onViewportChange,
    footer,
  },
  ref,
) {
  const { status } = useImageProbe(imageUrl);

  return (
    <div
      className={cn(
        "relative flex min-h-[280px] flex-col overflow-hidden rounded-xl border border-ink-500/20 bg-[#060a14]",
        className,
      )}
    >
      {(label || caption) && (
        <div className="pointer-events-none absolute left-3 top-3 z-[500] flex items-center gap-2">
          {label && (
            <span className="rounded-md border border-cyan-signal/30 bg-obsidian/80 px-2 py-0.5 font-mono text-[10px] uppercase tracking-widest text-cyan-signal backdrop-blur">
              {label}
            </span>
          )}
          {caption && (
            <span className="rounded-md border border-ink-500/25 bg-obsidian/70 px-2 py-0.5 text-[10px] text-ink-300 backdrop-blur">
              {caption}
            </span>
          )}
        </div>
      )}

      <div className="relative flex-1">
        {status === "loading" && (
          <div className="absolute inset-0 z-[400] grid place-items-center bg-[#060a14]">
            <Loader2 className="size-6 animate-spin text-cyan-signal" />
          </div>
        )}
        {status === "error" && (
          <div className="absolute inset-0 z-[400] grid place-items-center gap-2 bg-[#060a14] text-center">
            <div className="flex flex-col items-center gap-2 text-ink-400">
              <ImageOff className="size-6" />
              <p className="text-xs">Raster preview unavailable for this observation.</p>
            </div>
          </div>
        )}
        {imageUrl && status !== "error" && (
          <RasterMap
            ref={ref}
            imageUrl={imageUrl}
            width={width}
            height={height}
            overlayUrl={overlayUrl}
            overlayOpacity={overlayOpacity}
            boxes={boxes}
            interactive={interactive}
            onViewportChange={onViewportChange}
            className="absolute inset-0"
          />
        )}
        {!imageUrl && (
          <div className="absolute inset-0 grid place-items-center text-xs text-ink-500">
            No observation selected
          </div>
        )}
      </div>

      {footer && (
        <div className="border-t border-ink-500/15 bg-obsidian/60 px-3 py-2 text-[11px] text-ink-400">
          {footer}
        </div>
      )}
    </div>
  );
});
