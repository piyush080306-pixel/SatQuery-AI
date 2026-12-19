import {
  Upload,
  ScanLine,
  BrainCircuit,
  Layers,
  ShieldCheck,
  FileText,
  ChevronRight,
} from 'lucide-react';

const stages = [
  {
    icon: Upload,
    title: 'Ingestion',
    sub: 'Upload Manager + Validation',
    points: ['GeoTIFF / TIFF / PNG / JPEG', 'Metadata extraction (CRS, bands, bbox)', 'Modality detection: OPTICAL · MS · SAR'],
    color: 'cyan',
  },
  {
    icon: ScanLine,
    title: 'Preprocessing',
    sub: 'Geospatial Engine',
    points: ['Sensor-aware normalization', 'Reprojection · resampling · alignment', 'Pair overlap verification'],
    color: 'teal',
  },
  {
    icon: BrainCircuit,
    title: 'Agentic Orchestration',
    sub: 'Controller + Tool Executor',
    points: ['Query + input analysis', 'Task classification + planning', 'Model selection + sequential execution'],
    color: 'cyan',
  },
  {
    icon: Layers,
    title: 'Specialist Models',
    sub: 'VLM · Caption · Ground · CD · Fusion',
    points: ['Lazy-loaded model registry', 'Genuine inference, no fabrication', 'CPU + GPU device management'],
    color: 'teal',
  },
  {
    icon: ShieldCheck,
    title: 'Evidence + Confidence',
    sub: 'Validation Engine',
    points: ['Output structure verification', 'Calibrated confidence only', 'Warnings for incomplete evidence'],
    color: 'cyan',
  },
  {
    icon: FileText,
    title: 'Result + Report',
    sub: 'Generation + PDF Export',
    points: ['Structured JSON response', 'Auditable execution trace', 'Downloadable analysis report'],
    color: 'teal',
  },
];

const colorMap: Record<string, string> = {
  cyan: 'from-cyan-500/20 to-cyan-500/5 border-cyan-500/20 text-cyan-400',
  teal: 'from-teal-500/20 to-teal-500/5 border-teal-500/20 text-teal-400',
};

export default function Architecture() {
  return (
    <section id="architecture" className="relative py-24">
      <div className="absolute inset-0 bg-grid-pattern bg-[size:56px_56px] opacity-20" />
      <div className="section-pad relative">
        <div className="max-w-2xl mb-14">
          <div className="text-xs font-mono uppercase tracking-wider text-cyan-400 mb-3">
            Architecture
          </div>
          <h2 className="font-display text-3xl md:text-4xl font-bold text-white tracking-tight">
            From upload to evidence-grounded answer
          </h2>
          <p className="mt-4 text-ink-300 leading-relaxed">
            A modular pipeline keeps geospatial processing, AI inference, and evidence validation
            as independent subsystems. Every analysis produces an auditable execution trace.
          </p>
        </div>

        <div className="relative">
          {/* connecting line */}
          <div className="hidden lg:block absolute top-[42px] left-0 right-0 h-px bg-gradient-to-r from-transparent via-cyan-500/30 to-transparent" />

          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
            {stages.map((s, i) => (
              <div
                key={s.title}
                className="relative glass rounded-2xl p-6 card-hover animate-fade-up"
                style={{ animationDelay: `${i * 70}ms` }}
              >
                <div className="flex items-start justify-between mb-4">
                  <div
                    className={`w-11 h-11 rounded-xl bg-gradient-to-br ${colorMap[s.color]} border flex items-center justify-center`}
                  >
                    <s.icon className="w-5 h-5" />
                  </div>
                  <span className="font-mono text-xs text-ink-500">
                    {String(i + 1).padStart(2, '0')}
                  </span>
                </div>
                <h3 className="font-display text-lg font-semibold text-white">{s.title}</h3>
                <p className="text-xs text-ink-400 mb-4 font-mono">{s.sub}</p>
                <ul className="space-y-2">
                  {s.points.map((p) => (
                    <li key={p} className="flex items-start gap-2 text-sm text-ink-300">
                      <ChevronRight className="w-3.5 h-3.5 mt-0.5 text-cyan-500/60 shrink-0" />
                      {p}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
