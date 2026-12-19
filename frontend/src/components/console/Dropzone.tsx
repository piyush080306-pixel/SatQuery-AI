import { useCallback, useRef, useState } from "react";
import { FileUp, Loader2, UploadCloud } from "lucide-react";
import { cn } from "../../utils/cn";

interface DropzoneProps {
  onFiles: (files: File[]) => void;
  loading?: boolean;
  multiple?: boolean;
  accept?: string;
  title?: string;
  hint?: string;
  disabled?: boolean;
  className?: string;
  progress?: number | null;
}

const DEFAULT_ACCEPT = ".tif,.tiff,.png,.jpg,.jpeg";

/** Drag-and-drop ingest zone for GeoTIFF/TIFF and benchmark PNG/JPEG. */
export function Dropzone({
  onFiles,
  loading,
  multiple,
  accept = DEFAULT_ACCEPT,
  title = "Drop satellite imagery",
  hint = "GeoTIFF / TIFF preferred · PNG & JPEG require benchmark mode",
  disabled,
  className,
  progress,
}: DropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);

  const handleFiles = useCallback(
    (fileList: FileList | null) => {
      if (!fileList || fileList.length === 0) return;
      const files = Array.from(fileList);
      onFiles(multiple ? files : files.slice(0, 1));
    },
    [multiple, onFiles],
  );

  return (
    <div
      role="button"
      tabIndex={0}
      onClick={() => !disabled && inputRef.current?.click()}
      onKeyDown={(e) => {
        if ((e.key === "Enter" || e.key === " ") && !disabled) inputRef.current?.click();
      }}
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        if (!disabled) handleFiles(e.dataTransfer.files);
      }}
      className={cn(
        "group relative flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border border-dashed px-6 py-8 text-center transition",
        over
          ? "border-cyan-signal/70 bg-cyan-signal/[0.08]"
          : "border-ink-500/30 bg-white/[0.02] hover:border-cyan-signal/40 hover:bg-cyan-signal/[0.04]",
        disabled && "cursor-not-allowed opacity-50",
        className,
      )}
    >
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        multiple={multiple}
        className="hidden"
        onChange={(e) => {
          handleFiles(e.target.files);
          e.target.value = "";
        }}
      />
      <span className="grid size-11 place-items-center rounded-xl border border-cyan-signal/25 bg-cyan-signal/10 text-cyan-signal">
        {loading ? <Loader2 className="size-5 animate-spin" /> : <UploadCloud className="size-5" />}
      </span>
      <div>
        <p className="text-sm font-medium text-ink-100">{loading ? "Processing…" : title}</p>
        <p className="mt-0.5 text-xs text-ink-400">{hint}</p>
      </div>

      {typeof progress === "number" && (
        <div className="mt-1 h-1 w-full max-w-xs overflow-hidden rounded-full bg-ink-500/20">
          <div
            className="h-full rounded-full bg-cyan-signal transition-all"
            style={{ width: `${progress}%` }}
          />
        </div>
      )}

      <span className="mt-1 inline-flex items-center gap-1.5 text-[11px] text-ink-400">
        <FileUp className="size-3.5" />
        or click to browse
      </span>
    </div>
  );
}
