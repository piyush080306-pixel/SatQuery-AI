import { useEffect, useState } from 'react';
import {
  History as HistoryIcon,
  Loader2,
  ChevronRight,
  Layers,
  ImageIcon,
  Crosshair,
  GitCompareArrows,
  Blend,
  Sparkles,
  AlertTriangle,
} from 'lucide-react';
import { fetchRecentAnalyses, type AnalysisRow } from '@/lib/api';

const TASK_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  SINGLE_IMAGE_VQA: Layers,
  IMAGE_CAPTIONING: ImageIcon,
  TEXT_GROUNDED_DETECTION: Crosshair,
  BI_TEMPORAL_CHANGE: GitCompareArrows,
  OPTICAL_SAR_FUSION: Blend,
  AGENTIC_QUERY: Sparkles,
};

function timeAgo(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const min = Math.floor(diff / 60000);
  if (min < 1) return 'just now';
  if (min < 60) return `${min}m ago`;
  const hr = Math.floor(min / 60);
  if (hr < 24) return `${hr}h ago`;
  const day = Math.floor(hr / 24);
  return `${day}d ago`;
}

export default function History() {
  const [analyses, setAnalyses] = useState<AnalysisRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    fetchRecentAnalyses(12)
      .then((rows) => {
        if (alive) setAnalyses(rows);
      })
      .catch((e: Error) => {
        if (alive) setError(e.message);
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  return (
    <section id="history" className="relative py-24">
      <div className="section-pad">
        <div className="max-w-2xl mb-10">
          <div className="text-xs font-mono uppercase tracking-wider text-cyan-400 mb-3">
            Analysis History
          </div>
          <h2 className="font-display text-3xl md:text-4xl font-bold text-white tracking-tight">
            Persisted analysis runs
          </h2>
          <p className="mt-4 text-ink-300 leading-relaxed">
            Every analysis executed in the console is stored with its query, classified task,
            selected models, result, and processing duration. This list is loaded live from the
            database.
          </p>
        </div>

        {loading && (
          <div className="glass rounded-2xl p-10 flex items-center justify-center gap-3 text-ink-400">
            <Loader2 className="w-5 h-5 animate-spin text-cyan-400" />
            Loading analysis history…
          </div>
        )}

        {error && (
          <div className="glass rounded-2xl p-6 text-rose-300 border border-rose-500/20">
            Could not load history: {error}
          </div>
        )}

        {!loading && !error && analyses.length === 0 && (
          <div className="glass rounded-2xl p-10 text-center">
            <div className="w-12 h-12 mx-auto rounded-xl bg-white/5 border border-white/10 flex items-center justify-center mb-4">
              <HistoryIcon className="w-6 h-6 text-ink-400" />
            </div>
            <p className="text-sm text-ink-400 max-w-sm mx-auto">
              No analyses yet. Run an analysis in the console above and it will appear here,
              persisted to the database.
            </p>
          </div>
        )}

        {!loading && !error && analyses.length > 0 && (
          <div className="space-y-3">
            {analyses.map((a, i) => {
              const Icon = TASK_ICONS[a.task_type] ?? Sparkles;
              return (
                <div
                  key={a.id}
                  className="glass rounded-xl p-4 flex items-start gap-4 card-hover animate-fade-up"
                  style={{ animationDelay: `${i * 50}ms` }}
                >
                  <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-cyan-500/20 to-teal-500/10 border border-cyan-500/20 flex items-center justify-center shrink-0">
                    <Icon className="w-4 h-4 text-cyan-400" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap mb-1">
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-cyan-500/10 text-cyan-300 uppercase">
                        {a.task_type.replace(/_/g, ' ')}
                      </span>
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-300">
                        {a.status}
                      </span>
                      {a.confidence !== null && (
                        <span className="text-[10px] font-mono text-ink-400">
                          conf {a.confidence.toFixed(2)}
                        </span>
                      )}
                      <span className="text-[10px] text-ink-500 ml-auto shrink-0">
                        {timeAgo(a.created_at)}
                      </span>
                    </div>
                    <p className="text-sm text-white truncate mb-1.5">{a.query}</p>
                    <div className="flex items-center gap-3 flex-wrap">
                      <span className="text-[10px] text-ink-400 font-mono">
                        models: {a.selected_models.join(' · ')}
                      </span>
                      {a.processing_duration_ms !== null && (
                        <span className="text-[10px] text-ink-500 font-mono">
                          {a.processing_duration_ms}ms
                        </span>
                      )}
                      {a.warnings.length > 0 && (
                        <span className="inline-flex items-center gap-1 text-[10px] text-amber-300/80">
                          <AlertTriangle className="w-3 h-3" />
                          {a.warnings.length} warning{a.warnings.length > 1 ? 's' : ''}
                        </span>
                      )}
                    </div>
                  </div>
                  <ChevronRight className="w-4 h-4 text-ink-500 shrink-0 mt-1" />
                </div>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
