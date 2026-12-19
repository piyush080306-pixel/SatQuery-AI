import { useState, useRef, useEffect, useCallback } from 'react';
import {
  Terminal,
  Send,
  Image as ImageIcon,
  Layers,
  Crosshair,
  GitCompareArrows,
  Blend,
  Sparkles,
  CheckCircle2,
  XCircle,
  Loader2,
  AlertTriangle,
  ChevronRight,
  Satellite,
  Map as MapIcon,
  FileText,
  RotateCcw,
  Database,
  Upload,
} from 'lucide-react';
import { SAMPLE_QUERIES } from '@/data/capabilities';
import type { AnalysisResult, StepStatus } from '@/data/capabilities';
import {
  ApiError,
  fetchImages,
  generateReport,
  reportDownloadUrl,
  runAgentQuery,
  uploadImage,
  type SatelliteImageRow,
} from '@/lib/api';

type Phase = 'idle' | 'planning' | 'executing' | 'complete';

interface ConsoleImage {
  id: string;
  filename: string;
  modality: string;
  sizeLabel: string;
}

const TASK_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  SINGLE_IMAGE_VQA: Layers,
  IMAGE_CAPTIONING: ImageIcon,
  TEXT_GROUNDED_DETECTION: Crosshair,
  BI_TEMPORAL_CHANGE: GitCompareArrows,
  OPTICAL_SAR_FUSION: Blend,
  AGENTIC_QUERY: Sparkles,
};

function toConsoleImage(row: SatelliteImageRow): ConsoleImage {
  const bands = row.band_count ?? '?';
  const dims = row.width && row.height ? `${row.width} × ${row.height}` : '—';
  const suffix = row.modality === 'SAR' ? 'VV/VH' : `${bands} bands`;
  return {
    id: row.id,
    filename: row.filename,
    modality: row.modality,
    sizeLabel: `${dims} · ${suffix}`,
  };
}

function StatusBadge({ status }: { status: StepStatus }) {
  const map: Record<StepStatus, { icon: typeof CheckCircle2; cls: string; bg: string }> = {
    COMPLETED: { icon: CheckCircle2, cls: 'text-emerald-400', bg: 'bg-emerald-500/10' },
    RUNNING: { icon: Loader2, cls: 'text-cyan-400', bg: 'bg-cyan-500/10' },
    PENDING: { icon: Loader2, cls: 'text-ink-400', bg: 'bg-white/5' },
    SKIPPED: { icon: XCircle, cls: 'text-ink-500', bg: 'bg-white/5' },
    UNAVAILABLE: { icon: AlertTriangle, cls: 'text-amber-400', bg: 'bg-amber-500/10' },
    FAILED: { icon: XCircle, cls: 'text-rose-400', bg: 'bg-rose-500/10' },
  };
  const M = map[status];
  return (
    <span className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-mono ${M.bg} ${M.cls}`}>
      <M.icon className={`w-3 h-3 ${status === 'RUNNING' ? 'animate-spin' : ''}`} />
      {status}
    </span>
  );
}

export default function AnalysisConsole() {
  const [availableImages, setAvailableImages] = useState<ConsoleImage[]>([]);
  const [imagesLoading, setImagesLoading] = useState(true);
  const [imagesError, setImagesError] = useState<string | null>(null);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [query, setQuery] = useState('');
  const [phase, setPhase] = useState<Phase>('idle');
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [logLines, setLogLines] = useState<string[]>([]);
  const [runError, setRunError] = useState<string | null>(null);
  const [persistState, setPersistState] = useState<'idle' | 'saved'>('idle');
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadModality, setUploadModality] = useState('AUTO');
  const [benchmarkMode, setBenchmarkMode] = useState(false);
  const [reportState, setReportState] = useState<'idle' | 'generating' | 'ready' | 'error'>('idle');
  const [reportId, setReportId] = useState<string | null>(null);
  const logEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let alive = true;
    fetchImages()
      .then((rows) => {
        if (!alive) return;
        const imgs = rows.map(toConsoleImage);
        setAvailableImages(imgs);
        if (imgs.length > 0) setSelectedIds([imgs[0].id]);
      })
      .catch((e: Error) => {
        if (alive) setImagesError(e.message);
      })
      .finally(() => {
        if (alive) setImagesLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  const selectedImages = availableImages.filter((i) => selectedIds.includes(i.id));

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logLines]);

  const toggleImage = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    );
    setPhase('idle');
    setResult(null);
    setRunError(null);
    setReportState('idle');
    setReportId(null);
  };

  const appendLog = useCallback((line: string) => {
    setLogLines((prev) => [...prev, line]);
  }, []);

  const handleFiles = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploading(true);
    setUploadError(null);
    try {
      for (const file of Array.from(files)) {
        const { image, validation } = await uploadImage(file, {
          modality: uploadModality,
          benchmarkMode,
        });
        const consoleImage = toConsoleImage(image);
        setAvailableImages((prev) => [
          ...prev.filter((i) => i.id !== consoleImage.id),
          consoleImage,
        ]);
        setSelectedIds((prev) =>
          prev.includes(consoleImage.id) ? prev : [...prev, consoleImage.id],
        );
        if (!validation.valid && validation.errors.length > 0) {
          setUploadError(`${image.filename}: ${validation.errors.join('; ')}`);
        } else if (validation.warnings.length > 0) {
          setUploadError(`${image.filename}: ${validation.warnings.join('; ')}`);
        }
      }
    } catch (e) {
      setUploadError(e instanceof ApiError ? e.message : (e as Error).message);
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const runAnalysis = async () => {
    if (!query.trim() || selectedImages.length === 0) return;
    setPhase('planning');
    setResult(null);
    setRunError(null);
    setLogLines([]);
    setPersistState('idle');
    setReportState('idle');
    setReportId(null);

    appendLog(`agent: received query "${query}"`);
    appendLog(
      `agent: ${selectedImages.length} image(s) — ${selectedImages.map((i) => i.modality).join(', ')}`,
    );
    appendLog('agent: dispatching to backend controller…');

    try {
      setPhase('executing');
      const res = await runAgentQuery(
        query,
        selectedImages.map((i) => i.id),
      );

      // Replay the *real* execution trace returned by the backend.
      for (const step of res.trace.steps) {
        const detail = step.detail ? ` — ${step.detail}` : '';
        appendLog(`${step.tool}: ${step.status}${detail} (${step.durationMs}ms)`);
      }
      appendLog(`task_classifier: classified as ${res.task}`);
      appendLog(
        `workflow_planner: models — ${res.trace.selectedModels.join(', ') || 'none selected'}`,
      );
      appendLog(
        `done: execution ${res.trace.executionId} ${res.executionStatus.toLowerCase()} in ${res.trace.durationMs}ms`,
      );

      setResult(res);
      setPhase('complete');
      if (res.analysisId) {
        setPersistState('saved');
        appendLog('persisted: analysis + trace saved by backend');
      }
    } catch (e) {
      const message = e instanceof ApiError ? e.message : (e as Error).message;
      appendLog(`error: ${message}`);
      setRunError(message);
      setResult(null);
      setPhase('idle');
    }
  };

  const downloadReport = async () => {
    if (!result?.analysisId) return;
    setReportState('generating');
    try {
      const id = await generateReport(result.analysisId, 'PDF');
      setReportId(id);
      setReportState('ready');
      appendLog(`report: generated ${id}`);
      window.open(reportDownloadUrl(id), '_blank');
    } catch (e) {
      setReportState('error');
      appendLog(
        `report_error: ${e instanceof ApiError ? e.message : (e as Error).message}`,
      );
    }
  };

  const reset = () => {
    setPhase('idle');
    setResult(null);
    setLogLines([]);
    setQuery('');
    setRunError(null);
    setPersistState('idle');
    setReportState('idle');
    setReportId(null);
  };

  const taskLabel = result
    ? result.task.replace(/_/g, ' ')
    : phase !== 'idle'
      ? 'classifying…'
      : 'awaiting query';

  return (
    <section id="console" className="relative py-24">
      <div className="absolute inset-0 bg-radial-glow opacity-50" />
      <div className="section-pad relative">
        <div className="max-w-2xl mb-10">
          <div className="text-xs font-mono uppercase tracking-wider text-cyan-400 mb-3">
            Live Console
          </div>
          <h2 className="font-display text-3xl md:text-4xl font-bold text-white tracking-tight">
            Try the agentic analysis console
          </h2>
          <p className="mt-4 text-ink-300 leading-relaxed">
            Select sample imagery from the database, type a question, and watch the controller
            classify the task, select models, and execute the workflow. Every run is persisted
            with its execution trace.
          </p>
        </div>

        <div className="grid lg:grid-cols-12 gap-5">
          {/* LEFT: inputs */}
          <div className="lg:col-span-4 space-y-5">
            {/* image selector */}
            <div className="glass rounded-xl p-5">
              <div className="flex items-center gap-2 mb-4">
                <ImageIcon className="w-4 h-4 text-cyan-400" />
                <h3 className="text-sm font-semibold text-white">Input imagery</h3>
                <span className="ml-auto text-[10px] font-mono text-ink-400">
                  {selectedIds.length} selected
                </span>
              </div>

              {imagesLoading && (
                <div className="flex items-center gap-2 text-xs text-ink-400 py-4">
                  <Loader2 className="w-4 h-4 animate-spin text-cyan-400" />
                  Loading images from database…
                </div>
              )}
              {imagesError && (
                <div className="text-xs text-rose-300 py-3">
                  Could not load images: {imagesError}
                </div>
              )}

              {!imagesLoading && !imagesError && (
                <div className="space-y-2">
                  {availableImages.map((img) => {
                    const active = selectedIds.includes(img.id);
                    return (
                      <button
                        key={img.id}
                        onClick={() => toggleImage(img.id)}
                        className={`w-full text-left rounded-lg p-3 border transition-all ${
                          active
                            ? 'border-cyan-500/50 bg-cyan-500/5'
                            : 'border-white/5 bg-white/[0.02] hover:border-white/10'
                        }`}
                      >
                        <div className="flex items-center gap-2.5">
                          <div
                            className={`w-8 h-8 rounded-md flex items-center justify-center shrink-0 ${
                              active ? 'bg-cyan-500/20 text-cyan-300' : 'bg-white/5 text-ink-400'
                            }`}
                          >
                            {img.modality === 'SAR' ? (
                              <Satellite className="w-4 h-4" />
                            ) : (
                              <MapIcon className="w-4 h-4" />
                            )}
                          </div>
                          <div className="min-w-0 flex-1">
                            <div className="text-xs font-mono text-white truncate">
                              {img.filename}
                            </div>
                            <div className="text-[10px] text-ink-400 truncate">{img.sizeLabel}</div>
                          </div>
                          <span
                            className={`text-[9px] font-mono px-1.5 py-0.5 rounded shrink-0 ${
                              img.modality === 'SAR'
                                ? 'bg-amber-500/15 text-amber-300'
                                : img.modality === 'UNKNOWN'
                                  ? 'bg-ink-700 text-ink-400'
                                  : 'bg-emerald-500/15 text-emerald-300'
                            }`}
                          >
                            {img.modality}
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}
              <p className="mt-3 text-[10px] text-ink-500 leading-relaxed">
                Tip: select the optical + SAR pair for fusion, or two optical scenes for change
                detection.
              </p>

              <div className="mt-4 pt-4 border-t border-white/5">
                <div className="flex items-center gap-2 mb-2">
                  <Upload className="w-3.5 h-3.5 text-cyan-400" />
                  <span className="text-xs font-semibold text-white">Upload imagery</span>
                </div>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".tif,.tiff,.png,.jpg,.jpeg"
                  multiple
                  className="hidden"
                  onChange={(e) => handleFiles(e.target.files)}
                />
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={uploading}
                    className="flex-1 inline-flex items-center justify-center gap-2 px-3 py-2 rounded-md bg-white/5 text-ink-200 hover:bg-white/10 text-xs transition-colors disabled:opacity-40"
                  >
                    {uploading ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Upload className="w-3.5 h-3.5" />
                    )}
                    {uploading ? 'Uploading…' : 'Choose files'}
                  </button>
                  <select
                    value={uploadModality}
                    onChange={(e) => setUploadModality(e.target.value)}
                    className="bg-ink-950/60 border border-white/10 rounded-md px-2 text-xs text-white focus:outline-none focus:border-cyan-500/50"
                    aria-label="Modality"
                  >
                    <option value="AUTO">AUTO</option>
                    <option value="OPTICAL">OPTICAL</option>
                    <option value="MULTISPECTRAL">MULTISPECTRAL</option>
                    <option value="SAR">SAR</option>
                  </select>
                </div>
                <label className="mt-2 flex items-center gap-2 text-[10px] text-ink-400 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={benchmarkMode}
                    onChange={(e) => setBenchmarkMode(e.target.checked)}
                    className="accent-cyan-500"
                  />
                  Benchmark mode (required for PNG/JPEG)
                </label>
                {uploadError && (
                  <div className="mt-2 text-[10px] text-amber-300/90 bg-amber-500/5 border border-amber-500/20 rounded p-2">
                    {uploadError}
                  </div>
                )}
              </div>
            </div>

            {/* query input */}
            <div className="glass rounded-xl p-5">
              <div className="flex items-center gap-2 mb-3">
                <Terminal className="w-4 h-4 text-cyan-400" />
                <h3 className="text-sm font-semibold text-white">Natural-language query</h3>
              </div>
              <textarea
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                rows={3}
                placeholder="e.g. Describe the dominant land-cover types in this image."
                className="w-full bg-ink-950/60 border border-white/10 rounded-lg p-3 text-sm text-white placeholder:text-ink-500 focus:outline-none focus:border-cyan-500/50 resize-none font-mono"
              />
              <div className="mt-3 space-y-1.5">
                {SAMPLE_QUERIES.slice(0, 3).map((q) => (
                  <button
                    key={q}
                    onClick={() => setQuery(q)}
                    className="block w-full text-left text-xs text-ink-400 hover:text-cyan-300 transition-colors truncate"
                  >
                    <ChevronRight className="w-3 h-3 inline mr-1 text-cyan-500/50" />
                    {q}
                  </button>
                ))}
              </div>
              <div className="mt-4 flex gap-2">
                <button
                  onClick={runAnalysis}
                  disabled={
                    !query.trim() || selectedIds.length === 0 || phase === 'planning' || phase === 'executing'
                  }
                  className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-md bg-cyan-500 text-ink-950 font-medium text-sm hover:bg-cyan-400 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  {phase === 'planning' || phase === 'executing' ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Send className="w-4 h-4" />
                  )}
                  Run analysis
                </button>
                <button
                  onClick={reset}
                  className="inline-flex items-center justify-center gap-2 px-3 py-2.5 rounded-md glass text-ink-300 hover:text-white text-sm transition-colors"
                  aria-label="Reset"
                >
                  <RotateCcw className="w-4 h-4" />
                </button>
              </div>
            </div>
          </div>

          {/* CENTER + RIGHT: execution + result */}
          <div className="lg:col-span-8 space-y-5">
            {/* task header */}
            <div className="glass rounded-xl p-4 flex items-center gap-4">
              <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-cyan-500/20 to-teal-500/10 border border-cyan-500/20 flex items-center justify-center">
                {(() => {
                  const Icon = result ? TASK_ICONS[result.task] : Sparkles;
                  return <Icon className="w-5 h-5 text-cyan-400" />;
                })()}
              </div>
              <div className="flex-1 min-w-0">
                <div className="text-[10px] font-mono uppercase tracking-wider text-ink-400">
                  Classified task
                </div>
                <div className="text-sm font-semibold text-white truncate">{taskLabel}</div>
              </div>
              <div className="text-right">
                <div className="text-[10px] font-mono uppercase tracking-wider text-ink-400">
                  Status
                </div>
                <div
                  className={`text-sm font-mono ${
                    phase === 'complete' && result
                      ? result.executionStatus === 'COMPLETED'
                        ? 'text-emerald-400'
                        : result.executionStatus === 'UNAVAILABLE'
                          ? 'text-amber-400'
                          : 'text-rose-400'
                      : phase === 'idle'
                        ? 'text-ink-400'
                        : 'text-cyan-400'
                  }`}
                >
                  {phase === 'complete' && result
                    ? result.executionStatus
                    : phase === 'idle'
                      ? 'IDLE'
                      : 'RUNNING'}
                </div>
              </div>
            </div>

            {/* execution log */}
            <div className="glass rounded-xl overflow-hidden">
              <div className="flex items-center gap-2 px-4 py-3 border-b border-white/5 bg-ink-950/40">
                <Terminal className="w-4 h-4 text-cyan-400" />
                <span className="text-sm font-semibold text-white">Execution log</span>
                <span className="ml-auto text-[10px] font-mono text-ink-500">
                  {result ? result.trace.executionId : '—'}
                </span>
              </div>
              <div className="h-48 overflow-y-auto p-4 font-mono text-xs space-y-1 bg-ink-950/60">
                {logLines.length === 0 ? (
                  <div className="text-ink-500">
                    {'> awaiting query. select imagery and type a question to begin.'}
                  </div>
                ) : (
                  logLines.map((line, i) => (
                    <div key={i} className="text-ink-200 animate-slide-in">
                      <span className="text-cyan-500/60">{'›'}</span> {line}
                    </div>
                  ))
                )}
                {(phase === 'planning' || phase === 'executing') && (
                  <div className="text-cyan-400">
                    <span className="animate-blink">▋</span>
                  </div>
                )}
                {persistState === 'saved' && (
                  <div className="flex items-center gap-1.5 text-emerald-400">
                    <Database className="w-3 h-3" /> analysis + trace persisted
                  </div>
                )}
                <div ref={logEndRef} />
              </div>
            </div>

            {/* execution trace */}
            {result && (
              <div className="glass rounded-xl p-5 animate-fade-up">
                <div className="flex items-center gap-2 mb-4">
                  <Layers className="w-4 h-4 text-cyan-400" />
                  <h3 className="text-sm font-semibold text-white">Execution trace</h3>
                  <span className="ml-auto text-[10px] font-mono text-ink-400">
                    {result.trace.durationMs}ms total
                  </span>
                </div>
                <div className="space-y-2">
                  {result.trace.steps.map((step, i) => (
                    <div
                      key={i}
                      className="flex items-center gap-3 py-2 px-3 rounded-lg bg-white/[0.02] border border-white/5 animate-slide-in"
                      style={{ animationDelay: `${i * 60}ms` }}
                    >
                      <span className="font-mono text-[10px] text-ink-500 w-5 shrink-0">
                        {String(i + 1).padStart(2, '0')}
                      </span>
                      <div className="flex-1 min-w-0">
                        <div className="text-xs font-mono text-white truncate">{step.tool}</div>
                        <div className="text-[10px] text-ink-400 truncate">{step.detail}</div>
                      </div>
                      <span className="text-[10px] font-mono text-ink-500 shrink-0">
                        {step.durationMs}ms
                      </span>
                      <StatusBadge status={step.status} />
                    </div>
                  ))}
                </div>
                <div className="mt-4 flex items-center gap-2 text-xs text-ink-400">
                  <span className="text-ink-500">Models:</span>
                  {result.trace.selectedModels.map((m) => (
                    <span
                      key={m}
                      className="px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-300 font-mono text-[10px]"
                    >
                      {m}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* result */}
            {result && (
              <div className="glass-strong rounded-xl p-6 animate-fade-up">
                <div className="flex items-center gap-2 mb-4">
                  <Sparkles className="w-4 h-4 text-cyan-400" />
                  <h3 className="text-sm font-semibold text-white">Analysis result</h3>
                  {result.confidence !== null && (
                    <span
                      className="ml-auto inline-flex items-center gap-1.5 px-2 py-1 rounded-md bg-cyan-500/10 text-cyan-300 text-xs font-mono"
                      title={result.confidenceBasis ?? undefined}
                    >
                      confidence: {result.confidence.toFixed(2)}
                    </span>
                  )}
                  {result.confidence === null && (
                    <span
                      className="ml-auto inline-flex items-center gap-1.5 px-2 py-1 rounded-md bg-white/5 text-ink-400 text-xs font-mono"
                      title={result.confidenceBasis ?? undefined}
                    >
                      confidence: n/a
                    </span>
                  )}
                </div>

                {result.confidenceBasis && (
                  <p className="text-[10px] text-ink-500 font-mono mb-4">
                    basis: {result.confidenceBasis}
                  </p>
                )}

                <p className="text-sm text-ink-100 leading-relaxed mb-5">{result.answer}</p>

                {result.evidence.length > 0 && (
                  <div className="mb-5">
                    <div className="text-[10px] font-mono uppercase tracking-wider text-ink-400 mb-2">
                      Evidence
                    </div>
                    <div className="space-y-1.5">
                      {result.evidence.map((ev, i) => (
                        <div
                          key={i}
                          className="flex items-center gap-3 py-2 px-3 rounded-lg bg-white/[0.02] border border-white/5"
                        >
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-cyan-500/10 text-cyan-300 uppercase shrink-0">
                            {ev.kind}
                          </span>
                          <span className="text-xs text-white font-medium shrink-0">
                            {ev.label}
                          </span>
                          <span className="text-xs text-ink-400 font-mono truncate">
                            {ev.detail}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {result.warnings.length > 0 && (
                  <div className="space-y-1.5 mb-5">
                    {result.warnings.map((w, i) => (
                      <div
                        key={i}
                        className="flex items-start gap-2 text-xs text-amber-300/90 bg-amber-500/5 border border-amber-500/20 rounded-lg p-2.5"
                      >
                        <AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
                        {w}
                      </div>
                    ))}
                  </div>
                )}

                {(result.errors?.length ?? 0) > 0 && (
                  <div className="space-y-1.5 mb-5">
                    {result.errors!.map((err, i) => (
                      <div
                        key={i}
                        className="flex items-start gap-2 text-xs text-rose-300/90 bg-rose-500/5 border border-rose-500/20 rounded-lg p-2.5"
                      >
                        <XCircle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
                        {err}
                      </div>
                    ))}
                  </div>
                )}

                <div className="flex items-center gap-2 pt-4 border-t border-white/5">
                  <button
                    onClick={downloadReport}
                    disabled={!result.analysisId || reportState === 'generating'}
                    title={
                      result.analysisId
                        ? 'Generate and open a PDF report for this analysis'
                        : 'This run was not persisted, so no report can be generated'
                    }
                    className="inline-flex items-center gap-2 px-3 py-2 rounded-md bg-white/5 text-ink-200 hover:bg-white/10 text-xs transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                  >
                    {reportState === 'generating' ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <FileText className="w-3.5 h-3.5" />
                    )}
                    {reportState === 'ready' && reportId ? 'Open PDF report' : 'Download PDF report'}
                  </button>
                  <span className="text-[10px] text-ink-500 font-mono ml-auto">
                    model: {result.model}
                  </span>
                </div>
              </div>
            )}

            {/* placeholder when idle */}
            {!result && phase === 'idle' && (
              <div className="glass rounded-xl p-10 text-center">
                <div className="w-12 h-12 mx-auto rounded-xl bg-cyan-500/10 border border-cyan-500/20 flex items-center justify-center mb-4">
                  <Sparkles className="w-6 h-6 text-cyan-400" />
                </div>
                {runError ? (
                  <div className="max-w-md mx-auto flex items-start gap-2 text-left text-xs text-rose-300/90 bg-rose-500/5 border border-rose-500/20 rounded-lg p-3">
                    <XCircle className="w-4 h-4 mt-0.5 shrink-0" />
                    <div>
                      <div className="font-semibold mb-0.5">Analysis failed</div>
                      {runError}
                    </div>
                  </div>
                ) : (
                  <p className="text-sm text-ink-400 max-w-sm mx-auto">
                    Select one or more sample images (or upload your own), type a question, and run
                    the analysis. The agentic controller will classify the task and execute the
                    right workflow here.
                  </p>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
