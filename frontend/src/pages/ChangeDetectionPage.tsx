import { useCallback, useMemo, useRef, useState } from "react";
import type { Map as LeafletMap } from "leaflet";
import {
  ArrowLeftRight,
  Blend,
  GitCompareArrows,
  Layers,
  Link2,
  SlidersHorizontal,
  SplitSquareHorizontal,
  Sparkles,
  Wand2,
} from "lucide-react";
import { Panel, PanelHeader } from "../components/common/Panel";
import { Button } from "../components/common/Button";
import { Badge } from "../components/common/Badge";
import { Notice } from "../components/common/Notice";
import { EmptyState } from "../components/common/Feedback";
import { Dropzone } from "../components/console/Dropzone";
import { RasterFrame } from "../components/map/RasterFrame";
import { WipeCompare } from "../components/map/WipeCompare";
import type { RasterMapHandle } from "../components/map/RasterMap";
import { ResultPanel } from "../components/console/ResultPanel";
import { ExecutionTracePanel } from "../components/console/ExecutionTrace";
import { useConsoleStore, type SessionImage } from "../store/consoleStore";
import { useImageUpload } from "../hooks/useImages";
import { useDirectAnalysis } from "../hooks/useAgent";
import { useModels } from "../hooks/useModels";
import { describeError, artifactUrl, imagePreviewUrl } from "../services/api";
import { modalityMeta } from "../utils/status";
import { cn } from "../utils/cn";
import type { AnalysisResult } from "../types/api";

type Mode = "change" | "fusion";
type ViewMode = "split" | "wipe";

function ImageSelect({
  label,
  value,
  onChange,
  images,
  tone,
}: {
  label: string;
  value: string | null;
  onChange: (id: string) => void;
  images: SessionImage[];
  tone: "cyan" | "amber";
}) {
  return (
    <label className="block">
      <span
        className={cn(
          "mb-1 block font-mono text-[10px] uppercase tracking-widest",
          tone === "cyan" ? "text-cyan-signal" : "text-amber-tactical",
        )}
      >
        {label}
      </span>
      <select
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-lg border border-ink-500/25 bg-obsidian-800 px-3 py-2 text-xs text-ink-100 focus:border-cyan-signal/50 focus:outline-none"
      >
        <option value="" disabled>
          Select observation…
        </option>
        {images.map((image) => (
          <option key={image.id} value={image.id}>
            {image.filename} · {image.modality}
          </option>
        ))}
      </select>
    </label>
  );
}

export function ChangeDetectionPage() {
  const images = useConsoleStore((s) => s.images);
  const benchmarkMode = useConsoleStore((s) => s.benchmarkMode);
  const addImages = useConsoleStore((s) => s.addImages);
  const setLastResult = useConsoleStore((s) => s.setLastResult);

  const [mode, setMode] = useState<Mode>("change");
  const [viewMode, setViewMode] = useState<ViewMode>("split");
  const [imageA, setImageA] = useState<string | null>(null);
  const [imageB, setImageB] = useState<string | null>(null);
  const [threshold, setThreshold] = useState(0.75);
  const [changeModel, setChangeModel] = useState<"Siamese-U-Net" | "ChangeFormer">(
    "Siamese-U-Net",
  );
  const [fusionTask, setFusionTask] = useState("LAND_COVER");
  const [showHeatmap, setShowHeatmap] = useState(true);
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [pairInfo, setPairInfo] = useState<Record<string, unknown> | null>(null);

  const { uploadPair } = useImageUpload();
  const { changeDetection, opticalSar } = useDirectAnalysis();
  const { data: registeredModels = [] } = useModels();

  const refA = useRef<RasterMapHandle>(null);
  const refB = useRef<RasterMapHandle>(null);
  const syncing = useRef(false);

  const objA = images.find((i) => i.id === imageA) ?? null;
  const objB = images.find((i) => i.id === imageB) ?? null;

  const handlePairFiles = useCallback(
    async (files: File[]) => {
      if (files.length < 2) return;
      try {
        const data = await uploadPair.mutateAsync({ fileA: files[0], fileB: files[1], options: { benchmarkMode } });
        addImages(data.images);
        setPairInfo(data.pair_compatibility);
        if (data.images[0]) setImageA(data.images[0].id);
        if (data.images[1]) setImageB(data.images[1].id);
      } catch {
        /* surfaced via uploadPair.error */
      }
    },
    [addImages, benchmarkMode, uploadPair],
  );

  const syncFromA = useCallback((map: LeafletMap) => {
    if (syncing.current) return;
    syncing.current = true;
    const other = refB.current?.map;
    if (other) other.setView(map.getCenter(), map.getZoom(), { animate: false });
    syncing.current = false;
  }, []);

  const syncFromB = useCallback((map: LeafletMap) => {
    if (syncing.current) return;
    syncing.current = true;
    const other = refA.current?.map;
    if (other) other.setView(map.getCenter(), map.getZoom(), { animate: false });
    syncing.current = false;
  }, []);

  const run = useCallback(async () => {
    if (!imageA || !imageB) return;
    setResult(null);
    try {
      const data =
        mode === "change"
          ? await changeDetection.mutateAsync({
              image_id_a: imageA,
              image_id_b: imageB,
              threshold,
              classify_semantics: false,
              model_name: changeModel,
            })
          : await opticalSar.mutateAsync({
              optical_image_id: imageA,
              sar_image_id: imageB,
              task: fusionTask,
            });
      setResult(data);
      setLastResult(data);
    } catch {
      /* surfaced via mutation error */
    }
  }, [
    changeDetection,
    changeModel,
    fusionTask,
    imageA,
    imageB,
    mode,
    opticalSar,
    setLastResult,
    threshold,
  ]);

  const running = changeDetection.isPending || opticalSar.isPending;
  const error = changeDetection.error ?? opticalSar.error ?? uploadPair.error;

  const changeMapUrl = useMemo(() => {
    const item = result?.evidence.find((e) => e.kind === "change_map" || e.kind === "mask");
    return artifactUrl(item?.artifact_path ?? null);
  }, [result]);

  const previewA = objA ? imagePreviewUrl(objA.id, 1024) : null;
  const previewB = objB ? imagePreviewUrl(objB.id, 1024) : null;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex rounded-lg border border-ink-500/25 bg-white/[0.02] p-0.5">
          {(
            [
              { id: "change", label: "Bi-Temporal Change", icon: GitCompareArrows },
              { id: "fusion", label: "Optical–SAR Fusion", icon: Blend },
            ] as const
          ).map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => {
                setMode(id);
                setResult(null);
              }}
              className={cn(
                "inline-flex items-center gap-2 rounded-md px-3 py-1.5 text-xs transition",
                mode === id
                  ? "bg-cyan-signal/15 text-cyan-signal"
                  : "text-ink-300 hover:text-ink-100",
              )}
            >
              <Icon className="size-3.5" />
              {label}
            </button>
          ))}
        </div>
        {pairInfo && (
          <Badge
            tone={pairInfo.compatible === false ? "warning" : "success"}
            title={JSON.stringify(pairInfo)}
          >
            pair {pairInfo.compatible === false ? "mismatch" : "compatible"}
          </Badge>
        )}
      </div>

      {error && (
        <Notice tone="error" title="Request error">
          <p>{describeError(error)}</p>
        </Notice>
      )}

      <div className="grid gap-5 xl:grid-cols-[minmax(0,340px)_minmax(0,1fr)]">
        {/* Controls */}
        <div className="space-y-5">
          <Panel>
            <PanelHeader
              title="Observation Pair"
              subtitle="Upload a pair or pick from the session"
              icon={<Link2 className="size-4" />}
            />
            <div className="space-y-4 p-4">
              <Dropzone
                onFiles={handlePairFiles}
                multiple
                loading={uploadPair.isPending}
                title="Drop two observations"
                hint="Both files are ingested and checked for geospatial compatibility"
              />
              <div className="grid grid-cols-2 gap-3">
                <ImageSelect
                  label="Observation A"
                  value={imageA}
                  onChange={setImageA}
                  images={images}
                  tone="cyan"
                />
                <ImageSelect
                  label={mode === "fusion" ? "SAR (B)" : "Observation B"}
                  value={imageB}
                  onChange={setImageB}
                  images={images}
                  tone="amber"
                />
              </div>

              {objA && objB && (
                <div className="grid grid-cols-2 gap-2 text-[11px]">
                  {[objA, objB].map((image, index) => {
                    const meta = modalityMeta(image.modality);
                    return (
                      <div
                        key={image.id}
                        className="rounded-lg border border-ink-500/15 bg-white/[0.02] p-2"
                      >
                        <p className="mb-1 font-mono text-[10px] uppercase tracking-widest text-ink-500">
                          {index === 0 ? "A" : "B"} · {meta.label}
                        </p>
                        <p className="truncate text-ink-200">{image.filename}</p>
                        <p className="text-ink-500">
                          {image.width ?? "?"}×{image.height ?? "?"} · {image.band_count ?? "?"}b
                        </p>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </Panel>

          <Panel>
            <PanelHeader
              title="Analysis Controls"
              subtitle={mode === "change" ? "Threshold & view" : "Fusion task"}
              icon={<SlidersHorizontal className="size-4" />}
            />
            <div className="space-y-4 p-4">
              {mode === "change" ? (
                <div className="space-y-4">
                  <label className="block">
                    <span className="mb-1 block text-xs text-ink-300">Change model</span>
                    <select
                      value={changeModel}
                      onChange={(e) =>
                        setChangeModel(e.target.value as "Siamese-U-Net" | "ChangeFormer")
                      }
                      className="w-full rounded-lg border border-ink-500/25 bg-obsidian-800 px-3 py-2 text-xs text-ink-100 focus:border-cyan-signal/50 focus:outline-none"
                    >
                      {(["Siamese-U-Net", "ChangeFormer"] as const).map((name) => {
                        const model = registeredModels.find((item) => item.model_name === name);
                        const available = model?.availability_status === "AVAILABLE";
                        return (
                          <option key={name} value={name} disabled={!available}>
                            {name}{available ? "" : " (unavailable)"}
                          </option>
                        );
                      })}
                    </select>
                  </label>
                  <div className="mb-1 flex items-center justify-between text-xs text-ink-300">
                    <span>Change threshold</span>
                    <span className="font-mono text-cyan-signal">{threshold.toFixed(2)}</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.05}
                    value={threshold}
                    onChange={(e) => setThreshold(Number(e.target.value))}
                    className="w-full accent-cyan-signal"
                  />
                  <p className="mt-1 text-[10px] text-ink-500">
                    Pixels above this probability are flagged as changed in the binary mask.
                  </p>
                </div>
              ) : (
                <label className="block">
                  <span className="mb-1 block text-xs text-ink-300">Fusion task</span>
                  <select
                    value={fusionTask}
                    onChange={(e) => setFusionTask(e.target.value)}
                    className="w-full rounded-lg border border-ink-500/25 bg-obsidian-800 px-3 py-2 text-xs text-ink-100 focus:border-cyan-signal/50 focus:outline-none"
                  >
                    <option value="LAND_COVER">Land cover</option>
                    <option value="BUILT_UP">Built-up region</option>
                    <option value="WATER">Water body</option>
                  </select>
                </label>
              )}

              <div className="flex items-center justify-between text-xs text-ink-300">
                <span className="inline-flex items-center gap-1.5">
                  <Layers className="size-3.5 text-cyan-signal" />
                  Change heatmap overlay
                </span>
                <input
                  type="checkbox"
                  checked={showHeatmap}
                  onChange={(e) => setShowHeatmap(e.target.checked)}
                  className="accent-cyan-signal"
                />
              </div>

              <div className="flex items-center justify-between text-xs text-ink-300">
                <span className="inline-flex items-center gap-1.5">
                  <SplitSquareHorizontal className="size-3.5 text-cyan-signal" />
                  View
                </span>
                <div className="flex rounded-md border border-ink-500/25 p-0.5">
                  {(["split", "wipe"] as const).map((v) => (
                    <button
                      key={v}
                      onClick={() => setViewMode(v)}
                      className={cn(
                        "rounded px-2 py-0.5 text-[11px] capitalize transition",
                        viewMode === v ? "bg-cyan-signal/15 text-cyan-signal" : "text-ink-400",
                      )}
                    >
                      {v}
                    </button>
                  ))}
                </div>
              </div>

              <Button
                variant="primary"
                className="w-full"
                loading={running}
                disabled={!imageA || !imageB || imageA === imageB}
                icon={<Wand2 className="size-4" />}
                onClick={run}
              >
                Run {mode === "change" ? "change detection" : "optical–SAR fusion"}
              </Button>
              {imageA && imageB && imageA === imageB && (
                <p className="text-[11px] text-amber-tactical">
                  Observation A and B must differ.
                </p>
              )}
            </div>
          </Panel>
        </div>

        {/* Viewers */}
        <div className="space-y-5">
          <Panel>
            <PanelHeader
              title="Synchronized Observations"
              subtitle="Pan & zoom are locked across both canvases"
              icon={<ArrowLeftRight className="size-4" />}
              actions={
                <span className="inline-flex items-center gap-1.5 text-[10px] uppercase tracking-widest text-emerald-signal">
                  <Link2 className="size-3" /> synced
                </span>
              }
            />
            <div className="p-4">
              {!objA && !objB ? (
                <EmptyState
                  icon={SplitSquareHorizontal}
                  title="No observations staged"
                  description="Upload a pair of images or select two observations from the session to begin the comparison."
                  className="rounded-xl border border-dashed border-ink-500/25"
                />
              ) : viewMode === "wipe" ? (
                <WipeCompare
                  beforeUrl={previewA}
                  afterUrl={previewB}
                  beforeLabel={objA?.filename ?? "Observation A"}
                  afterLabel={objB?.filename ?? "Observation B"}
                  className="h-[420px]"
                />
              ) : (
                <div className="grid gap-4 lg:grid-cols-2">
                  <RasterFrame
                    ref={refA}
                    imageUrl={previewA}
                    width={objA?.width ?? 512}
                    height={objA?.height ?? 512}
                    label="A"
                    caption={objA?.filename}
                    onViewportChange={syncFromA}
                    className="h-[420px]"
                  />
                  <RasterFrame
                    ref={refB}
                    imageUrl={previewB}
                    width={objB?.width ?? 512}
                    height={objB?.height ?? 512}
                    label="B"
                    caption={objB?.filename}
                    overlayUrl={showHeatmap ? changeMapUrl : null}
                    overlayOpacity={0.6}
                    onViewportChange={syncFromB}
                    className="h-[420px]"
                  />
                </div>
              )}
            </div>
          </Panel>

          <Panel>
            <PanelHeader
              title="Change Analysis Result"
              subtitle="Model-generated map, statistics & trace"
              icon={<Sparkles className="size-4" />}
            />
            <div className="p-4">
              <ResultPanel result={result} />
              <div className="mt-4">
                <ExecutionTracePanel trace={result?.trace ?? null} running={running} />
              </div>
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}
