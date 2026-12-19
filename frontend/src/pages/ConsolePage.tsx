import { useCallback, useMemo, useState } from "react";
import {
  Boxes,
  Cpu,
  Database,
  FileDown,
  Layers3,
  ScanEye,
  Sparkles,
  Timer,
} from "lucide-react";
import { Panel, PanelHeader } from "../components/common/Panel";
import { StatCard } from "../components/common/StatCard";
import { Notice } from "../components/common/Notice";
import { Dropzone } from "../components/console/Dropzone";
import { ImageLibrary } from "../components/console/ImageLibrary";
import { QueryBuilder } from "../components/console/QueryBuilder";
import { ExecutionTracePanel } from "../components/console/ExecutionTrace";
import { ResultPanel } from "../components/console/ResultPanel";
import { useConsoleStore } from "../store/consoleStore";
import { useImageUpload } from "../hooks/useImages";
import { useAgentQuery } from "../hooks/useAgent";
import { useModelStatus } from "../hooks/useModels";
import { useGenerateReport } from "../hooks/useReports";
import { describeError, reportDownloadUrl } from "../services/api";
import { formatDuration } from "../utils/format";

export function ConsolePage() {
  const images = useConsoleStore((s) => s.images);
  const activeImageId = useConsoleStore((s) => s.activeImageId);
  const benchmarkMode = useConsoleStore((s) => s.benchmarkMode);
  const setBenchmarkMode = useConsoleStore((s) => s.setBenchmarkMode);
  const setActiveImage = useConsoleStore((s) => s.setActiveImage);
  const removeImage = useConsoleStore((s) => s.removeImage);
  const lastResult = useConsoleStore((s) => s.lastResult);
  const isRunning = useConsoleStore((s) => s.isRunning);

  const [query, setQuery] = useState("");
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);

  const { upload } = useImageUpload();
  const agentQuery = useAgentQuery();
  const modelStatus = useModelStatus();
  const generateReport = useGenerateReport();

  const handleFiles = useCallback(
    async (files: File[]) => {
      setUploadProgress(0);
      try {
        for (const file of files) {
          await upload.mutateAsync({
            file,
            options: {
              benchmarkMode,
              onProgress: setUploadProgress,
            },
          });
        }
      } catch {
        /* error surfaced below via upload.error */
      } finally {
        setUploadProgress(null);
      }
    },
    [benchmarkMode, upload],
  );

  const run = useCallback(() => {
    const imageIds = images.map((i) => i.id);
    agentQuery.mutate({ query: query.trim(), image_ids: imageIds });
  }, [agentQuery, images, query]);

  const handleGenerateReport = useCallback(async () => {
    if (!lastResult?.analysis_id) return;
    const report = await generateReport.mutateAsync({
      analysisId: lastResult.analysis_id,
      format: "PDF",
    });
    window.open(reportDownloadUrl(report.id), "_blank", "noopener");
  }, [generateReport, lastResult]);

  const stats = useMemo(
    () => ({
      available: modelStatus.data?.available ?? null,
      total: modelStatus.data?.total ?? null,
      device: modelStatus.data?.device?.resolved_device ?? "—",
      loaded: modelStatus.data?.loaded ?? null,
    }),
    [modelStatus.data],
  );

  const activeImage = images.find((i) => i.id === activeImageId) ?? images[0] ?? null;

  return (
    <div className="space-y-5">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Observations staged"
          value={images.length}
          hint={activeImage ? activeImage.filename : "none selected"}
          icon={Layers3}
          tone="cyan"
        />
        <StatCard
          label="Models available"
          value={stats.available === null ? "—" : `${stats.available}/${stats.total ?? "—"}`}
          hint={stats.loaded !== null ? `${stats.loaded} loaded in memory` : "querying registry"}
          icon={Boxes}
          tone="emerald"
        />
        <StatCard
          label="Inference device"
          value={stats.device}
          hint={stats.device === "cuda" ? "GPU acceleration active" : "CPU inference"}
          icon={Cpu}
          tone="amber"
        />
        <StatCard
          label="Last run"
          value={lastResult ? formatDuration(lastResult.processing_duration_ms) : "—"}
          hint={lastResult ? lastResult.status : "no analysis yet"}
          icon={Timer}
          tone={lastResult?.status === "COMPLETED" ? "emerald" : "neutral"}
        />
      </div>

      {(upload.isError || agentQuery.isError) && (
        <Notice tone="error" title="Request error">
          <p>{describeError(upload.error ?? agentQuery.error)}</p>
        </Notice>
      )}

      <div className="grid gap-5 xl:grid-cols-[minmax(0,360px)_minmax(0,1fr)_minmax(0,380px)]">
        {/* Ingest + query */}
        <div className="space-y-5">
          <Panel>
            <PanelHeader
              title="Ingest Observations"
              subtitle="GeoTIFF · TIFF · benchmark PNG/JPEG"
              icon={<ScanEye className="size-4" />}
            />
            <div className="space-y-4 p-4">
              <Dropzone
                onFiles={handleFiles}
                loading={upload.isPending}
                progress={uploadProgress}
                multiple
                title="Drop satellite imagery"
                hint="GeoTIFF/TIFF preferred · PNG & JPEG require benchmark mode"
              />

              <label className="flex cursor-pointer items-center justify-between rounded-lg border border-ink-500/20 bg-white/[0.02] px-3 py-2">
                <span className="text-xs text-ink-300">
                  Benchmark mode
                  <span className="block text-[10px] text-ink-500">
                    Allow PNG/JPEG benchmark imagery
                  </span>
                </span>
                <span
                  className={`relative inline-flex h-5 w-9 items-center rounded-full transition ${
                    benchmarkMode ? "bg-cyan-signal/60" : "bg-ink-500/40"
                  }`}
                >
                  <input
                    type="checkbox"
                    className="sr-only"
                    checked={benchmarkMode}
                    onChange={(e) => setBenchmarkMode(e.target.checked)}
                  />
                  <span
                    className={`inline-block size-3.5 transform rounded-full bg-white transition ${
                      benchmarkMode ? "translate-x-[18px]" : "translate-x-1"
                    }`}
                  />
                </span>
              </label>

              <div>
                <p className="mb-2 text-[11px] uppercase tracking-widest text-ink-500">
                  Session library
                </p>
                <ImageLibrary
                  images={images}
                  activeId={activeImageId}
                  onSelect={setActiveImage}
                  onRemove={removeImage}
                />
              </div>
            </div>
          </Panel>

          <Panel>
            <PanelHeader
              title="Query the Agent"
              subtitle="Controller selects the workflow"
              icon={<Sparkles className="size-4" />}
            />
            <div className="p-4">
              <QueryBuilder
                value={query}
                onChange={setQuery}
                onSubmit={run}
                running={isRunning}
                disabled={agentQuery.isPending}
                imageCount={images.length}
              />
            </div>
          </Panel>
        </div>

        {/* Results */}
        <Panel className="min-h-[420px]">
          <PanelHeader
            title="Grounded Result"
            subtitle="Answer · evidence · calibrated confidence"
            icon={<Sparkles className="size-4" />}
            actions={
              lastResult?.analysis_id && (
                <span className="hidden font-mono text-[10px] text-ink-500 md:inline">
                  {lastResult.analysis_id.slice(0, 12)}
                </span>
              )
            }
          />
          <div className="p-4">
            <ResultPanel
              result={lastResult}
              onGenerateReport={handleGenerateReport}
              generatingReport={generateReport.isPending}
            />
          </div>
        </Panel>

        {/* Execution trace */}
        <Panel strong className="xl:sticky xl:top-4 xl:max-h-[calc(100vh-7rem)]">
          <ExecutionTracePanel trace={lastResult?.trace ?? null} running={isRunning} />
        </Panel>
      </div>

      <Panel className="p-4">
        <div className="flex items-center gap-2 text-[11px] uppercase tracking-widest text-ink-400">
          <Database className="size-3.5 text-cyan-signal" />
          Honest-by-design
        </div>
        <p className="mt-2 text-xs leading-relaxed text-ink-400">
          SatQuery AI never fabricates predictions or confidence. When a specialist checkpoint is not
          deployed, the affected workflow returns an explicit{" "}
          <span className="text-amber-tactical">UNAVAILABLE</span> state and the trace records the
          reason — the interface reflects that truth rather than masking it.
        </p>
        <div className="mt-3 flex items-center gap-2">
          <FileDown className="size-3.5 text-ink-500" />
          <span className="text-[11px] text-ink-500">
            Completed analyses can be exported as auditable PDF/JSON reports from the Analysis
            History screen.
          </span>
        </div>
      </Panel>
    </div>
  );
}
