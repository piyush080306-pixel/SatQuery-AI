import { BarChart3, Database, FlaskConical, GitCompare } from 'lucide-react';
import { METRICS } from '@/data/capabilities';

const FARMLAND_IMG =
  'https://images.pexels.com/photos/34732063/pexels-photo-34732063.jpeg?auto=compress&cs=tinysrgb&h=650&w=940';

const cards = [
  {
    icon: Database,
    title: 'BigEarthNet.txt adaptation',
    body: 'LoRA fine-tuning of the vision-language backbone on BigEarthNet.txt image-text pairs, with before/after benchmark comparison and checkpoint provenance.',
  },
  {
    icon: FlaskConical,
    title: 'VRSBench · RSVQA · CDVQA',
    body: 'Captioning, grounding, and VQA evaluated against official splits using BLEU, METEOR, CIDEr, IoU, Acc@0.5/0.7, and the official VQA accuracy protocol.',
  },
  {
    icon: GitCompare,
    title: 'No test-set leakage',
    body: 'Evaluation runs are split-aware and reproducible. Results are machine-readable and stored with model version, dataset, and configuration metadata.',
  },
];

export default function Benchmarks() {
  return (
    <section id="benchmarks" className="relative py-24">
      <div className="section-pad">
        <div className="grid lg:grid-cols-12 gap-12 items-start">
          <div className="lg:col-span-5">
            <div className="text-xs font-mono uppercase tracking-wider text-cyan-400 mb-3">
              Evaluation
            </div>
            <h2 className="font-display text-3xl md:text-4xl font-bold text-white tracking-tight">
              Benchmarks, not bravado
            </h2>
            <p className="mt-4 text-ink-300 leading-relaxed">
              SatQuery AI is evaluated against established remote-sensing benchmarks with official
              protocols. Results are never fabricated — only measured metrics are recorded.
            </p>

            <div className="mt-8 space-y-4">
              {cards.map((c) => (
                <div key={c.title} className="flex gap-3.5">
                  <div className="w-9 h-9 rounded-lg bg-cyan-500/10 border border-cyan-500/20 flex items-center justify-center shrink-0">
                    <c.icon className="w-5 h-5 text-cyan-400" />
                  </div>
                  <div>
                    <h3 className="text-sm font-semibold text-white mb-1">{c.title}</h3>
                    <p className="text-sm text-ink-400 leading-relaxed">{c.body}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="lg:col-span-7 space-y-5">
            {/* benchmark table */}
            <div className="glass rounded-2xl overflow-hidden">
              <div className="flex items-center gap-2 px-5 py-4 border-b border-white/5">
                <BarChart3 className="w-4 h-4 text-cyan-400" />
                <h3 className="text-sm font-semibold text-white">Benchmark coverage</h3>
              </div>
              <div className="divide-y divide-white/5">
                {METRICS.map((m) => (
                  <div key={m.benchmark} className="px-5 py-4 hover:bg-white/[0.02] transition-colors">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-sm font-mono text-white">{m.benchmark}</span>
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-300">
                        {m.value}
                      </span>
                    </div>
                    <div className="text-xs text-ink-400">{m.task}</div>
                    <div className="text-xs text-cyan-300/70 font-mono mt-1">{m.metric}</div>
                    <div className="text-[10px] text-ink-500 mt-0.5">{m.note}</div>
                  </div>
                ))}
              </div>
            </div>

            {/* metric callout image */}
            <div className="relative glass rounded-2xl overflow-hidden">
              <div className="relative aspect-[16/7] overflow-hidden">
                <img src={FARMLAND_IMG} alt="Aerial farmland" className="w-full h-full object-cover" />
                <div className="absolute inset-0 bg-gradient-to-r from-ink-950 via-ink-950/60 to-transparent" />
                <div className="absolute inset-0 flex items-center px-6">
                  <div>
                    <div className="text-[10px] font-mono uppercase tracking-wider text-cyan-400 mb-1">
                      Sample evaluation scene
                    </div>
                    <div className="font-display text-xl font-semibold text-white max-w-xs">
                      Field parcels, land-cover segmentation benchmark
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
