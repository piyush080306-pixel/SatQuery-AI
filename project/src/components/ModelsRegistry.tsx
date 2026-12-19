import { useEffect, useState } from 'react';
import { CheckCircle2, XCircle, Cpu, HardDrive, Layers, Loader2 } from 'lucide-react';
import { fetchModels, type ModelRegistryRow } from '@/lib/api';

export default function ModelsRegistry() {
  const [models, setModels] = useState<ModelRegistryRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    fetchModels()
      .then((rows) => {
        if (alive) setModels(rows);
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
    <section id="models" className="relative py-24">
      <div className="section-pad">
        <div className="max-w-2xl mb-14">
          <div className="text-xs font-mono uppercase tracking-wider text-cyan-400 mb-3">
            Model Registry
          </div>
          <h2 className="font-display text-3xl md:text-4xl font-bold text-white tracking-tight">
            Specialist models, honestly reported
          </h2>
          <p className="mt-4 text-ink-300 leading-relaxed">
            Every model registers its version, supported modalities, checkpoint location, and
            availability. Unavailable models are shown explicitly — never faked as ready. This
            table is loaded live from the platform database.
          </p>
        </div>

        {loading && (
          <div className="glass rounded-2xl p-10 flex items-center justify-center gap-3 text-ink-400">
            <Loader2 className="w-5 h-5 animate-spin text-cyan-400" />
            Loading registered models…
          </div>
        )}

        {error && (
          <div className="glass rounded-2xl p-6 text-rose-300 border border-rose-500/20">
            Could not load models: {error}
          </div>
        )}

        {!loading && !error && (
          <>
            <div className="glass rounded-2xl overflow-hidden">
              <div className="hidden md:grid grid-cols-12 gap-4 px-6 py-3 border-b border-white/5 bg-ink-950/40 text-[10px] font-mono uppercase tracking-wider text-ink-400">
                <div className="col-span-3">Model</div>
                <div className="col-span-2">Type</div>
                <div className="col-span-2">Modalities</div>
                <div className="col-span-3">Checkpoint</div>
                <div className="col-span-1">Device</div>
                <div className="col-span-1 text-right">Status</div>
              </div>

              {models.map((m, i) => {
                const available = m.availability_status === 'AVAILABLE';
                return (
                  <div
                    key={m.id}
                    className="grid md:grid-cols-12 gap-2 md:gap-4 px-6 py-4 border-b border-white/5 last:border-0 hover:bg-white/[0.02] transition-colors animate-fade-up"
                    style={{ animationDelay: `${i * 60}ms` }}
                  >
                    <div className="md:col-span-3">
                      <div className="text-sm font-semibold text-white">{m.model_name}</div>
                      <div className="text-[10px] font-mono text-ink-500">v {m.model_version}</div>
                    </div>
                    <div className="md:col-span-2 text-sm text-ink-300">{m.model_type}</div>
                    <div className="md:col-span-2 flex flex-wrap gap-1">
                      {m.supported_modalities.map((mod) => (
                        <span
                          key={mod}
                          className={`text-[9px] font-mono px-1.5 py-0.5 rounded ${
                            mod === 'SAR'
                              ? 'bg-amber-500/15 text-amber-300'
                              : mod === 'UNKNOWN'
                                ? 'bg-ink-700 text-ink-400'
                                : 'bg-emerald-500/15 text-emerald-300'
                          }`}
                        >
                          {mod}
                        </span>
                      ))}
                    </div>
                    <div className="md:col-span-3 text-xs font-mono text-ink-400 truncate flex items-center gap-1.5">
                      <HardDrive className="w-3 h-3 shrink-0" />
                      {m.checkpoint_path ?? '—'}
                    </div>
                    <div className="md:col-span-1 text-[11px] text-ink-300 flex items-center gap-1">
                      <Cpu className="w-3 h-3 shrink-0" />
                      <span className="hidden md:inline">{m.device.split(' ')[0]}</span>
                    </div>
                    <div className="md:col-span-1 md:text-right">
                      {available ? (
                        <span className="inline-flex items-center gap-1 text-[11px] font-mono text-emerald-400">
                          <CheckCircle2 className="w-3.5 h-3.5" />
                          Ready
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-[11px] font-mono text-ink-500">
                          <XCircle className="w-3.5 h-3.5" />
                          Offline
                        </span>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="mt-6 flex items-start gap-3 glass rounded-xl p-4">
              <Layers className="w-4 h-4 text-cyan-400 mt-0.5 shrink-0" />
              <p className="text-xs text-ink-400 leading-relaxed">
                Models are lazy-loaded on first inference request and cached per device. CPU
                inference is supported for lightweight tests; GPU acceleration is used where
                available. Loading all checkpoints into memory simultaneously is intentionally
                avoided.
              </p>
            </div>
          </>
        )}
      </div>
    </section>
  );
}
